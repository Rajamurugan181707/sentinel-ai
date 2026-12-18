"""Sends the sign-in code. With no mail server configured it can write the code to the log, for development only."""
import json
import logging
import smtplib
import ssl
import urllib.request
from email.message import EmailMessage

from app.config import settings

log = logging.getLogger("sentinel.mail")


def email_ready() -> bool:
    return settings.email_login and bool(settings.brevo_api_key or settings.smtp_host or settings.email_dev_log)


def _subject_and_text(code: str) -> tuple[str, str]:
    return "Your SENTINEL AI sign-in code", (f"Your SENTINEL AI sign-in code is {code}\n\nIt works once and expires in {settings.code_minutes} minutes. "
                                              "If you did not ask for it, ignore this email; nobody can sign in without it.")


def _send_brevo(to: str, code: str) -> None:
    subject, text = _subject_and_text(code)
    sender = settings.smtp_from or settings.smtp_user
    if not sender:
        raise OSError("SENTINEL_SMTP_FROM must be set to a sender verified in Brevo")
    body = json.dumps({"sender": {"email": sender, "name": "SENTINEL AI"}, "to": [{"email": to}], "subject": subject, "textContent": text}).encode()
    req = urllib.request.Request("https://api.brevo.com/v3/smtp/email", data=body, method="POST",
                                 headers={"api-key": settings.brevo_api_key.get_secret_value(), "content-type": "application/json", "accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20):  # raises an OSError subclass on any HTTP or network failure
        pass


def send_code(to: str, code: str) -> None:
    if settings.brevo_api_key:
        return _send_brevo(to, code)
    if not settings.smtp_host:
        log.warning("DEV ONLY, no mail server set: the sign-in code for %s is %s", to, code)
        return
    msg = EmailMessage()
    msg["Subject"] = "Your SENTINEL AI sign-in code"
    msg["From"] = settings.smtp_from or settings.smtp_user or "sentinel@localhost"
    msg["To"] = to  # already checked to be one plain address, so it cannot carry extra headers
    msg.set_content(f"Your SENTINEL AI sign-in code is {code}\n\nIt works once and expires in {settings.code_minutes} minutes. "
                    "If you did not ask for it, ignore this email; nobody can sign in without it.")
    ctx = ssl.create_default_context()
    password = settings.smtp_password.get_secret_value() if settings.smtp_password else None
    if settings.smtp_port == 465:
        with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, context=ctx, timeout=20) as s:
            if settings.smtp_user:
                s.login(settings.smtp_user, password or "")
            s.send_message(msg)
    else:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as s:
            s.starttls(context=ctx)
            if settings.smtp_user:
                s.login(settings.smtp_user, password or "")
            s.send_message(msg)
