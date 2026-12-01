"""Run one synchronization of a source: fetch → ingest each listing in its own savepoint → report."""

import logging
import time
from datetime import UTC, datetime

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.listings import public as listings
from app.modules.sources.models import Source, SourceStatus, SyncJob, SyncStatus
from app.modules.sources.registry import get_adapter, get_source

logger = logging.getLogger(__name__)
MAX_STORED_ERRORS = 50


async def run_sync(session: AsyncSession, adapter_key: str, *, triggered_by: str = "schedule") -> SyncJob:
    """A failure of one source never affects others; a bad record never stops the whole sync."""
    source: Source = await get_source(session, adapter_key)
    adapter = get_adapter(adapter_key)
    job = SyncJob(source_id=source.id, status=SyncStatus.RUNNING, triggered_by=triggered_by, errors=[])
    session.add(job)
    started = datetime.now(UTC)
    job.started_at = started
    t0 = time.monotonic()
    await session.flush()

    if not adapter.is_configured():
        job.status = SyncStatus.FAILED
        job.errors = [{"error": "Источник не подключён (нет доступа или ключа)"}]
        source.status = SourceStatus.NOT_CONFIGURED
        job.finished_at = datetime.now(UTC)
        return job

    errors: list[dict[str, str]] = []
    try:
        async for raw in adapter.fetch(source.last_success_at):
            job.received_count += 1
            try:
                async with session.begin_nested():
                    res = await listings.ingest(session, source, raw, now=started)
                counter = {"created": "created_count", "updated": "updated_count", "unchanged": "unchanged_count"}
                setattr(job, counter[res.action], getattr(job, counter[res.action]) + 1)
            except Exception as exc:  # one broken record must not stop the sync
                job.error_count += 1
                if len(errors) < MAX_STORED_ERRORS:
                    errors.append({"external_id": raw.external_id, "error": f"{type(exc).__name__}: {exc}"[:500]})
        if adapter.full_snapshot:
            removed = await session.execute(
                update(listings.Listing)
                .where(
                    listings.Listing.source_id == source.id,
                    listings.Listing.status == listings.ListingStatus.ACTIVE,
                    listings.Listing.last_seen_at < started,
                )
                .values(status=listings.ListingStatus.REMOVED, removed_at=started)
            )
            job.dropped_count = removed.rowcount or 0  # type: ignore[attr-defined]
        job.status = SyncStatus.PARTIALLY_FAILED if job.error_count else SyncStatus.SUCCEEDED
        source.status = SourceStatus.ACTIVE
        source.last_success_at = started
        source.last_error = None
    except Exception as exc:
        logger.exception("sync_failed source=%s", adapter_key)
        job.status = SyncStatus.FAILED
        errors.append({"error": f"{type(exc).__name__}: {exc}"[:500]})
        source.status = SourceStatus.ERROR
        source.last_error = str(exc)[:1000]
    job.errors = errors
    source.last_sync_at = started
    job.finished_at = datetime.now(UTC)
    job.duration_ms = int((time.monotonic() - t0) * 1000)
    await session.flush()
    return job
