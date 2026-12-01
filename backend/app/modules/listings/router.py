import uuid

from fastapi import APIRouter, File, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select

from app.core.config import get_settings
from app.core.deps import DbSession
from app.core.errors import NotFound
from app.core.storage import put_bytes
from app.modules.auth.public import CurrentUser
from app.modules.listings import service
from app.modules.listings.importer import BadFile, new_job, process_import, read_table, template_xlsx
from app.modules.listings.models import ImportJob
from app.modules.listings.schemas import ImportJobOut, ListingDetail, ManualListingIn, SearchIn, SearchOut

router = APIRouter(tags=["listings"])


def _job_out(j: ImportJob) -> ImportJobOut:
    return ImportJobOut(
        id=j.id,
        filename=j.filename,
        status=j.status,
        total_rows=j.total_rows,
        created_count=j.created_count,
        updated_count=j.updated_count,
        failed_count=j.failed_count,
        skipped_quota=j.skipped_quota,
        errors=j.errors,
        created_at=j.created_at,
        finished_at=j.finished_at,
    )


@router.post("/search")
async def search(data: SearchIn, user: CurrentUser, session: DbSession) -> SearchOut:
    return await service.search(session, await service.get_viewer(session, user), data)


@router.get("/listings/quota")
async def quota(user: CurrentUser, session: DbSession) -> dict[str, int | None]:
    viewer = await service.get_viewer(session, user)
    limit = viewer.entitlements.limits.get(service.LIMIT_OWN_CARS)
    return {"own_cars_left": await service.own_cars_left(session, viewer), "own_cars_limit": limit}


@router.get("/listings/import/template")
async def import_template(_: CurrentUser) -> Response:
    return Response(
        template_xlsx(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="perekup-import-template.xlsx"'},
    )


@router.post("/listings/import", status_code=status.HTTP_202_ACCEPTED)
async def import_file(user: CurrentUser, session: DbSession, file: UploadFile = File(...)) -> ImportJobOut:
    s = get_settings()
    content = await file.read(s.import_max_bytes + 1)
    rows = read_table(file.filename or "file", content)  # validates type, size and columns up front
    viewer = await service.get_viewer(session, user)
    job = new_job(viewer, file.filename or "file")
    session.add(job)
    await session.flush()
    if s.tasks_inline or len(rows) <= s.import_inline_max_rows:
        await process_import(session, job, rows, viewer)
    else:
        job.file_key = f"imports/{user.id}/{job.id}"
        await put_bytes(job.file_key, content)
        await session.commit()
        from app.modules.listings.tasks import process_import_task

        process_import_task.delay(str(job.id))
    return _job_out(job)


@router.get("/listings/import")
async def list_imports(user: CurrentUser, session: DbSession) -> list[ImportJobOut]:
    rows = await session.scalars(
        select(ImportJob).where(ImportJob.user_id == user.id).order_by(ImportJob.created_at.desc()).limit(20)
    )
    return [_job_out(j) for j in rows]


@router.get("/listings/import/{job_id}")
async def get_import(job_id: uuid.UUID, user: CurrentUser, session: DbSession) -> ImportJobOut:
    job = await session.get(ImportJob, job_id)
    if job is None or job.user_id != user.id:
        raise NotFound("Загрузка не найдена")
    return _job_out(job)


@router.post("/listings", status_code=status.HTTP_201_CREATED)
async def add_listing(data: ManualListingIn, user: CurrentUser, session: DbSession) -> ListingDetail:
    return await service.add_manual(session, await service.get_viewer(session, user), data)


@router.get("/listings/{listing_id}")
async def get_listing(listing_id: uuid.UUID, user: CurrentUser, session: DbSession) -> ListingDetail:
    return await service.detail(session, await service.get_viewer(session, user), listing_id)


@router.delete("/listings/{listing_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_listing(listing_id: uuid.UUID, user: CurrentUser, session: DbSession) -> None:
    await service.archive_own(session, await service.get_viewer(session, user), listing_id)


__all__ = ["BadFile", "router"]
