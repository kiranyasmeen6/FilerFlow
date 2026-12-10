"""Send emails over SMTP with TLS (e.g. Gmail with an App Password). Optional: used for password reset links."""
import smtplib
from email.message import EmailMessage

from .config import get_settings


def email_configured() -> bool:
    return bool(get_settings().smtp_host)


def send_email(to: str, subject: str, body: str):
    s = get_settings()
    msg = EmailMessage()
    msg["From"] = s.smtp_from or s.smtp_user
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20) as server:
        server.starttls()
        if s.smtp_user:
            server.login(s.smtp_user, s.smtp_password)
        server.send_message(msg)
