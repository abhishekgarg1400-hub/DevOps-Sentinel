"""Optional SMTP email sender with graceful degradation when unconfigured."""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def send_email_notification(
    *,
    to_email: str,
    subject: str,
    body: str,
    max_retries: int = 2,
) -> tuple[bool, str | None]:
    """Send a plain-text alert email via configured SMTP settings.

    Returns (sent, error_message). Never raises so monitoring loops stay resilient.
    """
    settings = get_settings()
    if not settings.smtp_configured:
        return False, "SMTP not configured"

    msg = EmailMessage()
    msg["From"] = settings.smtp_from_email
    msg["To"] = to_email
    msg["Subject"] = f"[DevOps Sentinel] {subject}"
    msg.set_content(body)

    last_error: str | None = None
    for attempt in range(1, max_retries + 1):
        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
                if settings.smtp_use_tls:
                    server.starttls()
                if settings.smtp_username and settings.smtp_password:
                    server.login(settings.smtp_username, settings.smtp_password)
                server.send_message(msg)
            return True, None
        except Exception as exc:
            last_error = f"SMTP attempt {attempt} failed: {exc}"
            logger.warning(last_error)

    return False, last_error
