"""Load reference data (vehicle catalog, regions, cities) from backend/seeds. Idempotent upserts."""

import csv
import re
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models import CatalogAlias, CatalogGeneration, CatalogMake, CatalogModel, City, Region
from app.modules.catalog.normalize import canon

SEEDS_DIR = Path(__file__).resolve().parents[3] / "seeds"


def slugify(name: str) -> str:
    return re.sub(r"[^0-9a-zа-я]+", "-", name.lower().replace("ё", "е")).strip("-")


@dataclass
class GenSpec:
    name: str
    code: str
    year_from: int
    year_to: int | None
    aliases: list[str]


@dataclass
class ModelSpec:
    name: str
    name_ru: str
    body_type: str
    aliases: list[str]
    generations: list[GenSpec] = field(default_factory=list)


@dataclass
class MakeSpec:
    name: str
    name_ru: str
    aliases: list[str]
    models: list[ModelSpec] = field(default_factory=list)


def parse_catalog(text: str) -> list[MakeSpec]:
    makes: list[MakeSpec] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        kind, _, rest = line.partition(" ")
        parts = [p.strip() for p in rest.split("|")]
        aliases = [a.strip() for a in parts[-1].split(",") if a.strip()]
        try:
            if kind == "MAKE":
                makes.append(MakeSpec(parts[0], parts[1], aliases))
            elif kind == "MODEL":
                makes[-1].models.append(ModelSpec(parts[0], parts[1], parts[2], aliases))
            elif kind == "GEN":
                to = None if parts[3] == "-" else int(parts[3])
                makes[-1].models[-1].generations.append(GenSpec(parts[0], parts[1], int(parts[2]), to, aliases))
            else:
                raise ValueError(f"unknown record {kind}")
        except (IndexError, ValueError) as exc:
            raise ValueError(f"catalog.txt:{lineno}: {exc}") from exc
    return makes


async def seed_catalog(session: AsyncSession, text: str | None = None) -> dict[str, int]:
    specs = parse_catalog(text if text is not None else (SEEDS_DIR / "catalog.txt").read_text(encoding="utf-8"))
    stats = {"makes": 0, "models": 0, "generations": 0, "aliases": 0}
    alias_rows: list[CatalogAlias] = []

    def add_aliases(entity_type: str, entity_id: object, names: list[str]) -> None:
        seen: set[str] = set()
        for n in names:
            c = canon(n)
            if c and c not in seen:
                seen.add(c)
                alias_rows.append(CatalogAlias(entity_type=entity_type, entity_id=entity_id, alias_normalized=c))

    for order, m in enumerate(specs):
        make = await session.scalar(select(CatalogMake).where(CatalogMake.slug == slugify(m.name)))
        if make is None:
            make = CatalogMake(slug=slugify(m.name), name=m.name)
            session.add(make)
        make.name, make.name_ru, make.aliases, make.sort_order = m.name, m.name_ru, m.aliases, order
        await session.flush()
        stats["makes"] += 1
        add_aliases("make", make.id, [m.name, m.name_ru, *m.aliases])
        for md in m.models:
            model = await session.scalar(
                select(CatalogModel).where(CatalogModel.make_id == make.id, CatalogModel.slug == slugify(md.name))
            )
            if model is None:
                model = CatalogModel(make_id=make.id, slug=slugify(md.name), name=md.name)
                session.add(model)
            model.name, model.name_ru, model.body_type, model.aliases = md.name, md.name_ru, md.body_type, md.aliases
            await session.flush()
            stats["models"] += 1
            add_aliases("model", model.id, [md.name, md.name_ru, *md.aliases])
            for g in md.generations:
                gen = await session.scalar(
                    select(CatalogGeneration).where(
                        CatalogGeneration.model_id == model.id, CatalogGeneration.code == g.code
                    )
                )
                if gen is None:
                    gen = CatalogGeneration(model_id=model.id, code=g.code, name=g.name, year_from=g.year_from)
                    session.add(gen)
                gen.name, gen.year_from, gen.year_to, gen.aliases = g.name, g.year_from, g.year_to, g.aliases
                await session.flush()
                stats["generations"] += 1
                add_aliases("generation", gen.id, [g.name, g.code, *g.aliases])

    await session.execute(delete(CatalogAlias).where(CatalogAlias.source == "manual"))
    session.add_all(alias_rows)
    stats["aliases"] = len(alias_rows)
    await session.flush()
    return stats


async def seed_geo(session: AsyncSession) -> dict[str, int]:
    regions: dict[str, Region] = {r.code: r for r in await session.scalars(select(Region))}
    with (SEEDS_DIR / "regions.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            region = regions.get(row["code"])
            if region is None:
                region = Region(code=row["code"])
                session.add(region)
                regions[row["code"]] = region
            region.name, region.federal_district, region.utc_offset = (
                row["name"],
                row["federal_district"],
                row["utc_offset"],
            )
    await session.flush()
    cities: dict[str | None, City] = {c.fias_id: c for c in await session.scalars(select(City))}
    count = 0
    with (SEEDS_DIR / "cities.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            city = cities.get(row["fias_id"])
            if city is None:
                city = City(fias_id=row["fias_id"])
                session.add(city)
            city.region_id = regions[row["region_code"]].id
            city.name = row["name"]
            city.lat, city.lon = Decimal(row["lat"]), Decimal(row["lon"])
            city.population = int(row["population"] or 0)
            count += 1
    await session.flush()
    return {"regions": len(regions), "cities": count}
