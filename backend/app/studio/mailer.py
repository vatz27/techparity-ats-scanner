"""Email: sent through Brevo's HTTPS API when BREVO_API_KEY is set, else Resend's when RESEND_API_KEY is set, else over
SMTP when SMTP_HOST is set, else written to the server log (development). Render's free plan blocks SMTP ports."""

import json
import logging
import smtplib
import ssl
import urllib.error
import urllib.request
from email.message import EmailMessage
from email.utils import formataddr, parseaddr

from app.config import settings

log = logging.getLogger(__name__)

BREVO_URL = "https://api.brevo.com/v3/smtp/email"
RESEND_URL = "https://api.resend.com/emails"
NO_DOMAIN = (
    "Email can't reach this address yet: until a domain is verified in Resend, Skora can only email the Resend "
    "account's own address"
)
TIMEOUT_SECONDS = 15


class MailError(RuntimeError):
    pass


def mode() -> str:
    if settings.brevo_api_key:
        return "brevo"
    if settings.resend_api_key:
        return "resend"
    return "smtp" if settings.smtp_host else "log"


def _post(url: str, payload: dict, headers: dict) -> None:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "skora-mailer",
            **headers,
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS):
        pass


def _brevo(to: str, subject: str, body: str, reply_to: str, from_name: str) -> None:
    """Brevo sends from one sender address verified in the Brevo account (a Gmail address works, no domain needed)."""
    payload: dict = {
        "sender": {"name": from_name or "Skora", "email": settings.brevo_sender},
        "to": [{"email": to}],
        "subject": subject,
        "textContent": body,
    }
    if reply_to:
        payload["replyTo"] = {"email": reply_to}
    try:
        _post(BREVO_URL, payload, {"api-key": settings.brevo_api_key})
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:300].decode(errors="replace")
        log.error("Brevo refused the email to %s: %s %s", to, exc.code, detail)
        raise MailError("The email service didn't accept the message. Try again later") from exc
    except OSError as exc:
        log.exception("Could not reach Brevo to email %s", to)
        raise MailError("The email service didn't accept the message. Try again later") from exc


def _resend(to: str, subject: str, body: str, reply_to: str, from_name: str) -> None:
    sender = settings.resend_from
    if from_name:  # keep the configured address, show the given name
        sender = formataddr((from_name, parseaddr(sender)[1]))
    payload: dict = {"from": sender, "to": [to], "subject": subject, "text": body}
    if reply_to:
        payload["reply_to"] = reply_to
    try:
        _post(RESEND_URL, payload, {"Authorization": f"Bearer {settings.resend_api_key}"})
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:300].decode(errors="replace")
        log.error("Resend refused the email to %s: %s %s", to, exc.code, detail)
        if "verify a domain" in detail:  # Resend's test sender reaches only the Resend account's own address
            raise MailError(NO_DOMAIN) from exc
        raise MailError("The email service didn't accept the message. Try again later") from exc
    except OSError as exc:
        log.exception("Could not reach Resend to email %s", to)
        raise MailError("The email service didn't accept the message. Try again later") from exc


def _smtp(to: str, subject: str, body: str, reply_to: str, from_name: str) -> None:
    message = EmailMessage()
    message["From"] = formataddr((from_name, settings.smtp_from)) if from_name else settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    if reply_to:
        message["Reply-To"] = reply_to
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=TIMEOUT_SECONDS) as server:
            if settings.smtp_starttls:
                server.starttls(context=ssl.create_default_context())
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(message)
    except (smtplib.SMTPException, OSError) as exc:
        log.exception("Could not send email to %s", to)
        raise MailError("The email server didn't accept the message. Try again later") from exc


def send_mail(to: str, subject: str, body: str, *, reply_to: str = "", from_name: str = "") -> str:
    """Sends one plain-text email. Returns "brevo", "resend", "smtp" or "log"; raises MailError when the service refuses
    it."""
    sent_by = mode()
    if sent_by == "brevo":
        _brevo(to, subject, body, reply_to, from_name)
    elif sent_by == "resend":
        _resend(to, subject, body, reply_to, from_name)
    elif sent_by == "smtp":
        _smtp(to, subject, body, reply_to, from_name)
    else:
        log.info("Email is not configured, so this email was not sent.\nTo: %s\nSubject: %s\n\n%s", to, subject, body)
    return sent_by
