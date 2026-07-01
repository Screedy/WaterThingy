"""Minimal SMTP sender — stdlib only (smtplib + email.message).

Config comes from env (see core/config.py). `send_or_raise` raises `EmailError` (carrying a
human-readable detail) on any failure, so callers can decide what to do — invites refuse to
persist if the mail can't go out, and the SMTP-test endpoint surfaces the detail to the admin.

ponytail: synchronous send inside the request — fine at this scale. Move to a background
task/queue only if invites ever go out in bulk or the SMTP server is slow.
"""

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmailError(Exception):
    """Sending failed (unconfigured, connection, auth, rejected recipient, …).

    `str(EmailError)` is a human-readable detail safe to show an admin.
    """


def _deliver(to: str, subject: str, body_text: str, body_html: str | None = None) -> None:
    """Actually send. Raises smtplib/OSError on any SMTP/connection/auth error.

    Port 465 = implicit TLS (the socket is encrypted from the start — use SMTP_SSL, no
    STARTTLS). Any other port = plaintext connect then STARTTLS when SMTP_TLS is on. Getting
    this wrong is what yields "AUTH extension not supported": AUTH is only offered once the
    channel is actually encrypted.
    """
    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body_text)
    if body_html:
        msg.add_alternative(body_html, subtype="html")

    if settings.smtp_port == 465:
        smtp = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=15)
    else:
        smtp = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15)
    with smtp:
        if settings.smtp_port != 465 and settings.smtp_tls:
            smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password or "")
        smtp.send_message(msg)


def send_or_raise(to: str, subject: str, body_text: str, body_html: str | None = None) -> None:
    """Send, or raise EmailError with a readable detail (incl. when SMTP is unconfigured)."""
    if not settings.smtp_host:
        raise EmailError("SMTP is not configured — set SMTP_HOST (and friends) in your .env.")
    try:
        _deliver(to, subject, body_text, body_html)
    except Exception as exc:  # noqa: BLE001 — normalize to EmailError with a useful message
        logger.warning("Email to %s failed: %s: %s", to, type(exc).__name__, exc)
        raise EmailError(f"{type(exc).__name__}: {exc}") from exc
    logger.info("Sent email to %s: %s", to, subject)


def smtp_test(to: str) -> tuple[bool, str]:
    """Send a test message; return (ok, detail) — detail carries the real SMTP error."""
    try:
        send_or_raise(
            to,
            "WaterThing — SMTP test",
            "This is a test email from WaterThing. If you can read this, SMTP is working.",
        )
        return True, f"Test email sent to {to}."
    except EmailError as exc:
        return False, str(exc)


def demo() -> None:
    """Self-check: with SMTP unconfigured, both paths report it clearly (no crash)."""
    ok, detail = smtp_test("x@example.com")
    assert ok is False and "not configured" in detail


if __name__ == "__main__":
    demo()
    print("ok")
