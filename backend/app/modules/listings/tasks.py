import asyncio
import uuid

from app.worker import celery_app


async def _run_import(job_id: uuid.UUID) -> None:
    from app.core.db import dispose_engine, get_sessionmaker
    from app.core.storage import get_bytes
    from app.modules.listings.importer import BadFile, process_import, read_table
    from app.modules.listings.models import ImportJob
    from app.modules.listings.service import get_viewer
    from app.modules.users.public import User

    try:
        async with get_sessionmaker()() as session:
            job = await session.get(ImportJob, job_id)
            if job is None or job.file_key is None:
                return
            user = await session.get(User, job.user_id)
            assert user is not None
            try:
                rows = read_table(job.filename, await get_bytes(job.file_key))
                await process_import(session, job, rows, await get_viewer(session, user))
            except BadFile as exc:
                job.status, job.errors = "failed", [{"row": 0, "message": exc.detail}]
            await session.commit()
    finally:
        await dispose_engine()  # each task runs its own event loop


@celery_app.task(name="listings.process_import", queue="sync", acks_late=True)
def process_import_task(job_id: str) -> None:
    asyncio.run(_run_import(uuid.UUID(job_id)))
