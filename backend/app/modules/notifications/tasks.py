from typing import Any

from app.modules.notifications.email import OutgoingEmail, deliver_smtp
from app.worker import celery_app


@celery_app.task(
    name="notifications.send_email",
    queue="notifications",
    autoretry_for=(OSError,),
    retry_backoff=True,
    retry_backoff_max=600,
    max_retries=5,
)
def send_email_task(message: dict[str, Any]) -> None:
    deliver_smtp(OutgoingEmail(**message))
