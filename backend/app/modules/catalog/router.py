import uuid

from fastapi import APIRouter, Query
from sqlalchemy import func, or_, select

from app.core.deps import DbSession
from app.core.errors import NotFound
from app.modules.catalog import service
from app.modules.catalog.models import CatalogGeneration, CatalogMake, CatalogModel, City, Region
from app.modules.catalog.schemas import (
    CityOut,
    GenerationOut,
    MakeOut,
    ModelOut,
    NormalizeIn,
    NormalizeOut,
    RegionOut,
    SuggestItem,
)

router = APIRouter(prefix="/catalog", tags=["catalog"])


@router.get("/makes")
async def list_makes(session: DbSession) -> list[MakeOut]:
    rows = await session.scalars(select(CatalogMake).order_by(CatalogMake.name))
    return [MakeOut.model_validate(m) for m in rows]


@router.get("/makes/{make_id}/models")
async def list_models(make_id: uuid.UUID, session: DbSession) -> list[ModelOut]:
    rows = await session.scalars(
        select(CatalogModel).where(CatalogModel.make_id == make_id).order_by(CatalogModel.name)
    )
    return [ModelOut.model_validate(m) for m in rows]


@router.get("/models/{model_id}/generations")
async def list_generations(model_id: uuid.UUID, session: DbSession) -> list[GenerationOut]:
    rows = await session.scalars(
        select(CatalogGeneration).where(CatalogGeneration.model_id == model_id).order_by(CatalogGeneration.year_from)
    )
    return [GenerationOut.model_validate(g) for g in rows]


@router.get("/suggest")
async def suggest(session: DbSession, q: str = Query(min_length=1, max_length=60)) -> list[SuggestItem]:
    """Autocomplete for "марка модель" in Russian or Latin."""
    like = f"%{q.strip().lower()}%"
    rows = await session.execute(
        select(CatalogMake, CatalogModel)
        .join(CatalogModel, CatalogModel.make_id == CatalogMake.id)
        .where(
            or_(
                func.lower(CatalogMake.name + " " + CatalogModel.name).like(like),
                func.lower(func.coalesce(CatalogMake.name_ru, "") + " " + func.coalesce(CatalogModel.name_ru, "")).like(
                    like
                ),
                func.lower(CatalogModel.name).like(like),
                func.lower(func.coalesce(CatalogModel.name_ru, "")).like(like),
            )
        )
        .order_by(CatalogMake.sort_order, CatalogModel.name)
        .limit(15)
    )
    return [SuggestItem(label=f"{mk.name} {md.name}", make_id=mk.id, model_id=md.id) for mk, md in rows.tuples()]


@router.get("/regions")
async def list_regions(session: DbSession) -> list[RegionOut]:
    rows = await session.scalars(select(Region).order_by(Region.name))
    return [RegionOut.model_validate(r) for r in rows]


@router.get("/cities")
async def list_cities(
    session: DbSession,
    q: str | None = Query(default=None, max_length=60),
    region_id: uuid.UUID | None = None,
    limit: int = Query(default=20, ge=1, le=100),
) -> list[CityOut]:
    stmt = select(City)
    if q:
        stmt = stmt.where(func.lower(City.name).startswith(q.strip().lower()))
    if region_id:
        stmt = stmt.where(City.region_id == region_id)
    rows = await session.scalars(stmt.order_by(City.population.desc()).limit(limit))
    return [CityOut.model_validate(c) for c in rows]


@router.post("/normalize")
async def normalize(data: NormalizeIn, session: DbSession) -> NormalizeOut:
    m = await service.normalize_title(session, data.text, data.year)
    make = await session.get(CatalogMake, m.make_id) if m.make_id else None
    model = await session.get(CatalogModel, m.model_id) if m.model_id else None
    gen = await session.get(CatalogGeneration, m.generation_id) if m.generation_id else None
    if make is None and model is None and m.confidence == "none" and not data.text.strip():
        raise NotFound()
    return NormalizeOut(
        make=MakeOut.model_validate(make) if make else None,
        model=ModelOut.model_validate(model) if model else None,
        generation=GenerationOut.model_validate(gen) if gen else None,
        year=m.year,
        confidence=m.confidence,
        notes=m.notes,
    )
