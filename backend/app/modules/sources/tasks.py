import asyncio

from app.worker import celery_app


async def _run(adapter_key: str, triggered_by: str) -> None:
    from app.core.db import dispose_engine, get_sessionmaker
    from app.modules.sources.sync import run_sync

    try:
        async with get_sessionmaker()() as session:
            await run_sync(session, adapter_key, triggered_by=triggered_by)
            await session.commit()
    finally:
        await dispose_engine()


@celery_app.task(name="sources.sync", queue="sync")
def sync_source_task(adapter_key: str, triggered_by: str = "schedule") -> None:
    asyncio.run(_run(adapter_key, triggered_by))
