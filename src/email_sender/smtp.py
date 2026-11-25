"""
SMTP connection management.
Supports single-send and persistent session for bulk sending.
"""

import smtplib
import ssl
from typing import Optional


def send_via_gmail(
    message,
    sender_email: str,
    sender_password: str,
    recipient_email: str,
    session: Optional[smtplib.SMTP] = None,
) -> None:
    """
    Send an email via Gmail SMTP.
    If a persistent session is provided it is reused,
    otherwise a new connection is opened and closed.
    """
    if session is not None:
        session.send_message(
            message,
            from_addr=sender_email,
            to_addrs=[recipient_email],
        )
        return

    ctx = ssl.create_default_context()
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as srv:
        srv.ehlo()
        srv.starttls(context=ctx)
        srv.ehlo()
        srv.login(sender_email, sender_password)
        srv.send_message(
            message,
            from_addr=sender_email,
            to_addrs=[recipient_email],
        )


def open_smtp_session(
    sender_email: str,
    sender_password: str,
) -> smtplib.SMTP:
    """
    Open and authenticate a persistent SMTP session.
    Caller is responsible for calling session.quit().
    """
    ctx = ssl.create_default_context()
    srv = smtplib.SMTP("smtp.gmail.com", 587, timeout=30)
    srv.ehlo()
    srv.starttls(context=ctx)
    srv.ehlo()
    srv.login(sender_email, sender_password)
    return srv
