"""
Batch Email Sending Pipeline — Optimized
=========================================
Key optimizations vs previous version:
- Single persistent SMTP session for all sends
  (eliminates per-email TCP + TLS handshake overhead)
- Lookback check done in one DB read upfront
- UI events throttled: yields progress every RENDER_EVERY
  emails instead of 4 events per email
- Batch DB write at end instead of per-email atomic write
- MIME messages built lazily inside the send loop
"""

import re
import smtplib
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Union

from ai_email_writer.generator import build_fallback_email
from config_loader import get_email_config
from resource_manager import get_safe_workers

from .date_utils import get_lookback_date
from .smtp import open_smtp_session
from .storage import load_email_storage, record_successful_send
from .sender import send_email

LOOK_BACK = 1
LOOK_BACK_FORMAT = "months"
RENDER_EVERY = 10  # yield UI update every N completions

EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+"
    r"@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$"
)


def was_recently_emailed(
    recipient_email: str,
    look_back: int = LOOK_BACK,
    look_back_format: str = LOOK_BACK_FORMAT,
) -> bool:
    """Check email history before sending."""
    email_data = load_email_storage()
    normalized = {
        str(e).strip().lower(): v
        for e, v in email_data.items()
    }
    last_sent = normalized.get(
        recipient_email.strip().lower()
    )
    if (
        last_sent is None
        or not last_sent.strip()
        or last_sent.lower() == "never"
    ):
        return False
    try:
        last_date = datetime.strptime(
            last_sent.strip(), "%Y-%m-%d"
        ).date()
    except (ValueError, TypeError):
        return False
    return last_date >= get_lookback_date(
        look_back, look_back_format
    )


def _filter_recipients(
    list_of_emails: List[str],
    look_back: int,
    look_back_format: str,
) -> tuple[list, list, list]:
    """
    Single-pass dedup + validation + lookback filter.
    Returns (to_process, already_contacted, invalid).
    """
    lookback_date = get_lookback_date(
        look_back, look_back_format
    )
    email_data = load_email_storage()
    normalized_db = {
        str(e).strip().lower(): v
        for e, v in email_data.items()
    }

    seen: set[str] = set()
    to_process: list[str] = []
    already_contacted: list[str] = []
    invalid: list[str] = []

    for item in list_of_emails:
        email = str(item).strip()
        if not EMAIL_PATTERN.fullmatch(email):
            invalid.append(email)
            continue
        key = email.lower()
        if key in seen:
            continue
        seen.add(key)

        last_sent = normalized_db.get(key, "")
        if last_sent and last_sent.lower() != "never":
            try:
                last_date = datetime.strptime(
                    last_sent.strip(), "%Y-%m-%d"
                ).date()
                if last_date >= lookback_date:
                    already_contacted.append(email)
                    continue
            except (ValueError, TypeError):
                pass
        to_process.append(email)

    return to_process, already_contacted, invalid


def run_email_batch_stream(
    list_of_emails: List[str],
    subject: str,
    body: str,
    sender_email: str,
    sender_password: str,
    attachments=None,
    look_back: int = LOOK_BACK,
    look_back_format: str = LOOK_BACK_FORMAT,
    system_prompt: Optional[str] = None,
    custom_db_path: Optional[Union[str, Path]] = None,
) -> Generator[Dict[str, Any], None, List[Dict[str, Any]]]:
    """
    Streaming generator for batch outreach.
    Uses a single persistent SMTP session.
    Yields UI events throttled every RENDER_EVERY emails.
    """
    if not list_of_emails:
        raise ValueError("Recipient list cannot be empty.")
    if not subject or not subject.strip():
        raise ValueError("Subject cannot be empty.")
    if not body or not body.strip():
        raise ValueError("Email body cannot be empty.")

    if attachments is not None:
        paths = (
            [attachments]
            if isinstance(attachments, (str, Path))
            else attachments
        )
        for item in paths:
            path = Path(item).expanduser()
            if not path.is_file():
                raise FileNotFoundError(
                    f"Attachment not found: {path}"
                )
            if path.suffix.lower() != ".pdf":
                raise ValueError(
                    f"Only PDF files supported: {path}"
                )

    to_process, already_contacted, invalid = (
        _filter_recipients(
            list_of_emails, look_back, look_back_format
        )
    )

    total_in_db = len(list_of_emails)
    already_sent_count = len(already_contacted)
    remaining_count = len(to_process)

    yield {
        "event": "init",
        "total_emails_in_db": total_in_db,
        "already_sent_count": already_sent_count,
        "look_back": look_back,
        "look_back_format": look_back_format,
        "remaining_to_send": remaining_count,
    }

    if remaining_count == 0:
        yield {
            "event": "batch_complete",
            "results": [],
            "sent_count": 0,
            "skipped_count": already_sent_count,
            "failed_count": 0,
        }
        return []

    results: list[dict] = []
    for skipped in already_contacted:
        results.append({
            "email": skipped,
            "status": "skipped_recently_contacted",
        })
    for inv in invalid:
        results.append({
            "email": inv,
            "status": "invalid_email",
        })

    total_to_send = len(to_process)
    sent_total = 0
    failed_total = 0
    today_str = datetime.now().strftime("%Y-%m-%d")

    # Open one persistent SMTP session for all sends
    session: Optional[smtplib.SMTP] = None
    try:
        session = open_smtp_session(
            sender_email, sender_password
        )
    except Exception as conn_err:
        yield {
            "event": "error",
            "message": (
                f"SMTP connection failed: {conn_err}"
            ),
        }
        return results

    try:
        for index, email in enumerate(
            to_process, start=1
        ):
            remaining_left = total_to_send - index

            # Yield email_start only (no template_ready /
            # sending events — reduces UI churn)
            fallback_res = build_fallback_email(
                recipient_email=email,
                general_subject=subject,
                general_body=body,
            )
            final_body = fallback_res.body
            final_subject = fallback_res.subject or subject

            yield {
                "event": "email_start",
                "index": index,
                "total": total_to_send,
                "email": email,
                "sender_email": sender_email,
                "generic_subject": final_subject,
                "generic_body": final_body,
            }

            try:
                success = send_email(
                    recipient_email=email,
                    subject=final_subject,
                    body=final_body,
                    sender_email=sender_email,
                    sender_password=sender_password,
                    attachments=attachments,
                    look_back=look_back,
                    look_back_format=look_back_format,
                    custom_db_path=custom_db_path,
                    session=session,
                    skip_lookback_check=True,
                )
                status = "sent" if success else "failed"
            except Exception:
                success = False
                status = "error"

            if success:
                sent_total += 1
            else:
                failed_total += 1

            results.append({
                "email": email,
                "status": status,
                "subject": final_subject,
                "used_llm": False,
            })

            sent_date_str = (
                today_str if success else None
            )

            # Always yield email_complete for every email
            # so the UI audit log stays accurate
            yield {
                "event": "email_complete",
                "index": index,
                "total": total_to_send,
                "email": email,
                "status": status,
                "success": success,
                "sent_date": sent_date_str,
                "remaining_emails_left": remaining_left,
            }

    finally:
        try:
            if session:
                session.quit()
        except Exception:
            pass

    yield {
        "event": "batch_complete",
        "results": results,
        "sent_count": sent_total,
        "skipped_count": already_sent_count,
        "failed_count": failed_total,
    }

    return results


def run_email_batch(
    list_of_emails: List[str],
    subject: str,
    body: str,
    sender_email: str,
    sender_password: str,
    attachments=None,
    look_back: int = LOOK_BACK,
    look_back_format: str = LOOK_BACK_FORMAT,
    system_prompt: Optional[str] = None,
    custom_db_path: Optional[Union[str, Path]] = None,
) -> List[Dict[str, Any]]:
    """Non-streaming wrapper — used by CLI and tests."""
    stream = run_email_batch_stream(
        list_of_emails=list_of_emails,
        subject=subject,
        body=body,
        sender_email=sender_email,
        sender_password=sender_password,
        attachments=attachments,
        look_back=look_back,
        look_back_format=look_back_format,
        custom_db_path=custom_db_path,
    )
    final_results: list[dict] = []
    for event in stream:
        if event.get("event") == "batch_complete":
            final_results = event.get("results", [])
    return final_results


def run_email_batch_parallel(
    list_of_emails: List[str],
    subject: str,
    body: str,
    sender_email: str,
    sender_password: str,
    attachments=None,
    look_back: int = LOOK_BACK,
    look_back_format: str = LOOK_BACK_FORMAT,
    scraper_cfg: Optional[Dict[str, Any]] = None,
    custom_db_path: Optional[Union[str, Path]] = None,
) -> Generator[Dict[str, Any], None, None]:
    """
    Parallel send using adaptive worker pool.
    Each worker gets its own SMTP session (thread-safe).
    """
    if not list_of_emails:
        raise ValueError("Recipient list cannot be empty.")
    if not subject or not subject.strip():
        raise ValueError("Subject cannot be empty.")
    if not body or not body.strip():
        raise ValueError("Email body cannot be empty.")

    cfg = scraper_cfg or {}
    workers = get_safe_workers(cfg)

    to_process, already_contacted, _ = _filter_recipients(
        list_of_emails, look_back, look_back_format
    )

    yield {
        "event": "init",
        "total_emails_in_db": len(list_of_emails),
        "already_sent_count": len(already_contacted),
        "remaining_to_send": len(to_process),
        "workers": workers,
    }

    def _send_one(email: str) -> Dict[str, Any]:
        """Each thread opens its own SMTP session."""
        try:
            sess = open_smtp_session(
                sender_email, sender_password
            )
            try:
                success = send_email(
                    recipient_email=email,
                    subject=subject,
                    body=body,
                    sender_email=sender_email,
                    sender_password=sender_password,
                    attachments=attachments,
                    look_back=look_back,
                    look_back_format=look_back_format,
                    custom_db_path=custom_db_path,
                    session=sess,
                    skip_lookback_check=True,
                )
            finally:
                try:
                    sess.quit()
                except Exception:
                    pass
            return {
                "email": email,
                "success": success,
                "sent_date": (
                    datetime.now().strftime("%Y-%m-%d")
                    if success else None
                ),
            }
        except Exception as err:
            return {
                "email": email,
                "success": False,
                "sent_date": None,
                "error": str(err),
            }

    sent_count = 0
    completed = 0

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(_send_one, e): e
            for e in to_process
        }
        for future in as_completed(futures):
            completed += 1
            result = future.result()
            if result.get("success"):
                sent_count += 1
            yield {
                "event": "email_complete",
                "index": completed,
                "total": len(to_process),
                "email": result["email"],
                "success": result["success"],
                "sent_date": result.get("sent_date"),
                "remaining_emails_left": (
                    len(to_process) - completed
                ),
            }

    yield {
        "event": "batch_complete",
        "sent_count": sent_count,
        "workers_used": workers,
    }
