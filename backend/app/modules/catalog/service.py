import time
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models import (
    CatalogAlias,
    CatalogGeneration,
    CatalogMake,
    CatalogModel,
    CatalogUnmatched,
    City,
    Region,
)
from app.modules.catalog.normalize import CITY_SLANG, CatalogIndex, Gen, Match, canon, match_parts, match_title

_CACHE: tuple[float, CatalogIndex] | None = None
CACHE_TTL_SEC = 300


async def build_index(session: AsyncSession) -> CatalogIndex:
    index = CatalogIndex()
    aliases: dict[uuid.UUID, list[str]] = {}
    for a in await session.scalars(select(CatalogAlias)):
        aliases.setdefault(a.entity_id, []).append(a.alias_normalized)
    for make in await session.scalars(select(CatalogMake)):
        index.add_make(make.id, aliases.get(make.id, []))
    for model in await session.scalars(select(CatalogModel)):
        index.add_model(model.id, model.make_id, aliases.get(model.id, []))
    for g in await session.scalars(select(CatalogGeneration)):
        index.add_generation(Gen(g.id, g.model_id, g.name, g.year_from, g.year_to, frozenset(aliases.get(g.id, []))))
    return index


async def get_index(session: AsyncSession, *, refresh: bool = False) -> CatalogIndex:
    global _CACHE
    if refresh or _CACHE is None or time.monotonic() - _CACHE[0] > CACHE_TTL_SEC:
        _CACHE = (time.monotonic(), await build_index(session))
    return _CACHE[1]


def invalidate_index() -> None:
    global _CACHE
    _CACHE = None


async def normalize_title(session: AsyncSession, text: str, year: int | None = None) -> Match:
    return match_title(await get_index(session), text, year)


async def normalize_parts(
    session: AsyncSession, make: str | None, model: str | None, generation: str | None, year: int | None
) -> Match:
    return match_parts(await get_index(session), make, model, generation, year)


async def record_unmatched(session: AsyncSession, kind: str, raw: str, context: dict[str, object]) -> None:
    value = canon(raw)[:300]
    if not value:
        return
    stmt = insert(CatalogUnmatched).values(
        id=uuid.uuid4(),
        kind=kind,
        raw_value=raw[:300],
        value_normalized=value,
        context=context,
        last_seen_at=datetime.now(UTC),
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=["kind", "value_normalized"],
        set_={"occurrences": CatalogUnmatched.occurrences + 1, "last_seen_at": datetime.now(UTC)},
    )
    await session.execute(stmt)


async def find_city(session: AsyncSession, name: str, region_id: uuid.UUID | None = None) -> City | None:
    """Exact (case-insensitive) city name, slang ("спб", "мск"), biggest city wins on ambiguity."""
    raw = name.strip()
    target = CITY_SLANG.get(canon(raw), raw)
    stmt = select(City).where(func.lower(func.replace(City.name, "ё", "е")) == target.lower().replace("ё", "е"))
    if region_id:
        stmt = stmt.where(City.region_id == region_id)
    city: City | None = await session.scalar(stmt.order_by(City.population.desc()).limit(1))
    return city


async def find_region(session: AsyncSession, name: str) -> Region | None:
    q = name.strip().lower()
    region: Region | None = await session.scalar(
        select(Region).where(func.lower(Region.name).contains(q)).order_by(func.length(Region.name)).limit(1)
    )
    return region
