"""Email delivery behind one function. Backend chosen by EMAIL_BACKEND."""

import logging
import smtplib
from dataclasses import asdict, dataclass
from email.message import EmailMessage

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OutgoingEmail:
    to: str
    subject: str
    text: str


# Used by EMAIL_BACKEND=memory (tests).
outbox: list[OutgoingEmail] = []


def deliver_smtp(message: OutgoingEmail) -> None:
    settings = get_settings()
    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = message.to
    msg["Subject"] = message.subject
    msg.set_content(message.text)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_use_tls:
            smtp.starttls()
        if settings.smtp_user and settings.smtp_password:
            smtp.login(settings.smtp_user, settings.smtp_password.get_secret_value())
        smtp.send_message(msg)


def send_email(message: OutgoingEmail) -> None:
    backend = get_settings().email_backend
    if backend == "memory":
        outbox.append(message)
    elif backend == "console":
        logger.info("email to=%s subject=%s\n%s", message.to, message.subject, message.text)
    elif backend == "smtp":
        deliver_smtp(message)
    else:
        from app.modules.notifications.tasks import send_email_task

        send_email_task.delay(asdict(message))
