"""Celery application. Queues follow ТЗ 16.2; failed tasks end up in `dlq` via the failure handler."""

import logging
from typing import Any

from celery import Celery
from celery.signals import task_failure
from kombu import Queue

import app.db_models  # noqa: F401  (register every ORM model for the worker process)
from app.core.config import get_settings
from app.core.logging import configure_logging

QUEUES = ("default", "sync", "analytics", "photo_ai", "notifications", "maintenance", "dlq")

settings = get_settings()
celery_app = Celery("perekup", broker=settings.celery_broker_url)
celery_app.conf.update(
    task_queues=[Queue(name) for name in QUEUES],
    task_default_queue="default",
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    beat_schedule={
        # Refresh the demo sandbox daily; real sources get their own schedules when they are enabled.
        "demo-sync": {"task": "sources.sync", "schedule": 24 * 3600, "args": ("demo",)},
        "torgi-sync": {"task": "sources.sync", "schedule": 3 * 3600, "args": ("torgi_gov",)},
    },
    imports=[
        "app.modules.notifications.tasks",
        "app.modules.health.tasks",
        "app.modules.listings.tasks",
        "app.modules.sources.tasks",
    ],
)

logger = logging.getLogger(__name__)


@task_failure.connect
def _to_dead_letter(
    sender: Any = None,
    task_id: str | None = None,
    exception: BaseException | None = None,
    args: Any = None,
    kwargs: Any = None,
    **_: Any,
) -> None:
    """Record terminally failed tasks in the `dlq` queue for inspection and manual replay."""
    if sender is None or sender.name == "maintenance.dead_letter":
        return
    celery_app.send_task(
        "maintenance.dead_letter",
        kwargs={"task": sender.name, "task_id": task_id, "error": repr(exception), "args": args, "kwargs": kwargs},
        queue="dlq",
    )


configure_logging(settings.log_level)
