"""Minimal SMTP sender — stdlib only (smtplib + email.message).

Config comes from env (see core/config.py). When SMTP isn't configured the send is a
logged no-op so the app runs fine without mail; callers don't need to special-case it.

ponytail: synchronous send inside the request — fine at this scale. Move to a background
task/queue only if invites ever go out in bulk or the SMTP server is slow.
"""

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


def send_email(to: str, subject: str, body_text: str, body_html: str | None = None) -> bool:
    """Send a plain-text (optionally + HTML) email. Returns True if actually sent.

    Returns False (and logs) when SMTP is unconfigured — not an error, just disabled.
    """
    if not settings.smtp_host:
        logger.warning("SMTP not configured (SMTP_HOST unset) — skipping email to %s: %s", to, subject)
        return False

    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body_text)
    if body_html:
        msg.add_alternative(body_html, subtype="html")

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_tls:
            smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password or "")
        smtp.send_message(msg)
    logger.info("Sent email to %s: %s", to, subject)
    return True


def demo() -> None:
    """Self-check: unconfigured send is a no-op returning False, never raises."""
    assert send_email("x@example.com", "s", "b") is False


if __name__ == "__main__":
    demo()
    print("ok")
