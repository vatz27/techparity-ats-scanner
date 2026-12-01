"""Outreach email: sent over SMTP when SMTP_HOST is set, otherwise written to the server log (development)."""

import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr

from app.config import settings

log = logging.getLogger(__name__)


class MailError(RuntimeError):
    pass


def mode() -> str:
    return "smtp" if settings.smtp_host else "log"


def send_mail(to: str, subject: str, body: str, *, reply_to: str = "", from_name: str = "") -> str:
    """Sends one plain-text email. Returns "smtp" or "log"; raises MailError when the SMTP server refuses it."""
    if not settings.smtp_host:
        log.info("SMTP is not configured, so this email was not sent.\nTo: %s\nSubject: %s\n\n%s", to, subject, body)
        return "log"
    message = EmailMessage()
    message["From"] = formataddr((from_name, settings.smtp_from)) if from_name else settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    if reply_to:
        message["Reply-To"] = reply_to
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
            if settings.smtp_starttls:
                server.starttls(context=ssl.create_default_context())
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(message)
    except (smtplib.SMTPException, OSError) as exc:
        log.exception("Could not send email to %s", to)
        raise MailError("The email server didn't accept the message. Try again later") from exc
    return "smtp"
