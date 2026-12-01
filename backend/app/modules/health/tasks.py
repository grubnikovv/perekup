from app.worker import celery_app


@celery_app.task(name="maintenance.ping", queue="maintenance")
def ping() -> str:
    return "pong"


@celery_app.task(name="maintenance.dead_letter", queue="dlq")
def dead_letter(**payload: object) -> None:
    """Placeholder consumer for the DLQ. Workers do NOT listen on `dlq` by default, so failed
    tasks stay in Redis for inspection; an admin replay tool consumes them (stage 9)."""
