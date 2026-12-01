"""Source status for everyone (honest "not connected") and admin controls (ТЗ 2.6)."""

from datetime import datetime

from fastapi import APIRouter, status
from pydantic import BaseModel
from sqlalchemy import select

from app.core.config import get_settings
from app.core.deps import DbSession
from app.core.errors import NotFound
from app.modules.auth.public import AdminUser, CurrentUser
from app.modules.sources.models import Source, SyncJob
from app.modules.sources.registry import ADAPTERS, ensure_sources

router = APIRouter(tags=["sources"])


class SourceOut(BaseModel):
    key: str
    name: str
    source_type: str
    status: str
    is_demo: bool
    is_platform: bool
    last_sync_at: datetime | None
    last_success_at: datetime | None


class SyncJobOut(BaseModel):
    id: str
    status: str
    triggered_by: str
    started_at: datetime | None
    finished_at: datetime | None
    duration_ms: int | None
    received_count: int
    created_count: int
    updated_count: int
    unchanged_count: int
    dropped_count: int
    error_count: int
    errors: list[dict[str, object]]


class AdminSourceOut(SourceOut):
    last_error: str | None
    sync_interval_sec: int | None
    jobs: list[SyncJobOut]


def _src(s: Source) -> dict[str, object]:
    return {
        "key": s.adapter_key,
        "name": s.name,
        "source_type": s.source_type,
        "status": s.status,
        "is_demo": s.is_demo,
        "is_platform": s.is_platform,
        "last_sync_at": s.last_sync_at,
        "last_success_at": s.last_success_at,
    }


def _job(j: SyncJob) -> SyncJobOut:
    return SyncJobOut(
        id=str(j.id),
        status=j.status,
        triggered_by=j.triggered_by,
        started_at=j.started_at,
        finished_at=j.finished_at,
        duration_ms=j.duration_ms,
        received_count=j.received_count,
        created_count=j.created_count,
        updated_count=j.updated_count,
        unchanged_count=j.unchanged_count,
        dropped_count=j.dropped_count,
        error_count=j.error_count,
        errors=j.errors,
    )


@router.get("/sources")
async def list_sources(_: CurrentUser, session: DbSession) -> list[SourceOut]:
    rows = await session.scalars(select(Source).where(Source.is_platform.is_(True)).order_by(Source.name))
    return [SourceOut.model_validate(_src(s)) for s in rows]


@router.get("/admin/sources")
async def admin_sources(_: AdminUser, session: DbSession) -> list[AdminSourceOut]:
    await ensure_sources(session)
    out = []
    for s in await session.scalars(select(Source).order_by(Source.name)):
        jobs = await session.scalars(
            select(SyncJob).where(SyncJob.source_id == s.id).order_by(SyncJob.started_at.desc()).limit(5)
        )
        out.append(
            AdminSourceOut.model_validate(
                {
                    **_src(s),
                    "last_error": s.last_error,
                    "sync_interval_sec": s.sync_interval_sec,
                    "jobs": [_job(j) for j in jobs],
                }
            )
        )
    return out


@router.post("/admin/sources/{key}/sync", status_code=status.HTTP_202_ACCEPTED)
async def admin_sync(key: str, _: AdminUser, session: DbSession) -> dict[str, str]:
    if key not in ADAPTERS or not ADAPTERS[key].is_platform:
        raise NotFound("Источник не найден")
    if get_settings().tasks_inline:
        from app.modules.sources.sync import run_sync

        job = await run_sync(session, key, triggered_by="admin")
        return {"status": job.status}
    from app.modules.sources.tasks import sync_source_task

    sync_source_task.delay(key, "admin")
    return {"status": "queued"}
