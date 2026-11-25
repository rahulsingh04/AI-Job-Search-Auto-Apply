"""
Single email send logic.
Supports optional shared SMTP session for bulk sending.
"""

import smtplib
from datetime import date, datetime
from pathlib import Path
from typing import Optional, Union

from .date_utils import get_lookback_date
from .builder import build_email_message
from .smtp import send_via_gmail
from .storage import (
    load_email_storage,
    save_email_storage,
    record_successful_send,
)


def send_email(
    recipient_email: str,
    subject: str,
    body: str,
    sender_email: str,
    sender_password: str,
    attachments=None,
    look_back: int = 1,
    look_back_format: str = "months",
    custom_db_path: Optional[Union[str, Path]] = None,
    session: Optional[smtplib.SMTP] = None,
    skip_lookback_check: bool = False,
) -> bool:
    """
    Send one email with duplicate-send protection.
    Pass session= to reuse a persistent SMTP connection.
    Pass skip_lookback_check=True when batch has already
    filtered recipients to avoid redundant DB reads.
    Returns True on success, False otherwise.
    """
    try:
        if not recipient_email or not recipient_email.strip():
            raise ValueError("Recipient email cannot be empty.")
        if not sender_email or not sender_email.strip():
            raise ValueError("Sender email cannot be empty.")
        if not sender_password:
            raise ValueError("Sender password cannot be empty.")
        if not subject or not subject.strip():
            raise ValueError("Subject cannot be empty.")
        if not body or not body.strip():
            raise ValueError("Email body cannot be empty.")

        if not skip_lookback_check:
            lookback_date = get_lookback_date(
                look_back, look_back_format
            )
            email_data = load_email_storage()
            today = date.today()
            recipient_key = next(
                (
                    e for e in email_data
                    if str(e).strip().lower()
                    == recipient_email.strip().lower()
                ),
                recipient_email,
            )
            raw = str(
                email_data.get(recipient_key, "")
            ).strip()

            if raw and raw.lower() != "never":
                last_date = _parse_date(raw)
                if last_date is None:
                    raise ValueError(
                        f"Invalid stored date for "
                        f"{recipient_email}: {raw!r}"
                    )
                normalized = last_date.strftime("%Y-%m-%d")
                if raw != normalized:
                    email_data[recipient_key] = normalized
                    save_email_storage(email_data)
                if last_date >= lookback_date:
                    return False

        message = build_email_message(
            recipient_email=recipient_email,
            subject=subject,
            body=body,
            sender_email=sender_email,
            attachments=attachments,
        )

        send_via_gmail(
            message=message,
            sender_email=sender_email,
            sender_password=sender_password,
            recipient_email=recipient_email,
            session=session,
        )

    except ValueError as exc:
        print(f"Email sending failed: {exc}")
        return False
    except Exception as exc:
        print(f"Email sending failed: {exc}")
        return False

    today_str = date.today().strftime("%Y-%m-%d")
    try:
        record_successful_send(
            recipient_email=recipient_email,
            sending_date=today_str,
            custom_path=custom_db_path,
        )
    except Exception as exc:
        print(
            f"Sent to {recipient_email} but history "
            f"save failed: {exc}"
        )
        return True

    return True


def _parse_date(raw: str) -> Optional[date]:
    """Try common date formats, return date or None."""
    formats = (
        "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y",
        "%d.%m.%Y", "%Y/%m/%d", "%Y.%m.%d",
        "%d/%m/%y", "%d-%m-%y", "%d.%m.%y",
        "%d-%b-%Y", "%d %b %Y", "%d %B %Y",
        "%B %d, %Y", "%b %d, %Y",
    )
    try:
        return datetime.fromisoformat(
            raw.replace("Z", "+00:00")
        ).date()
    except (ValueError, TypeError):
        pass
    for fmt in formats:
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None
