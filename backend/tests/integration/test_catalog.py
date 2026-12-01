import pytest
from sqlalchemy import func, select, text

from app.core.db import get_sessionmaker
from app.modules.catalog.models import CatalogGeneration, CatalogMake, CatalogModel, City
from app.modules.catalog.seed import parse_catalog
from app.modules.catalog.service import find_city, normalize_title
from tests.conftest import Client

API = "/api/v1"


async def _names(match: object) -> tuple[str | None, str | None, str | None]:
    async with get_sessionmaker()() as s:
        make = await s.get(CatalogMake, match.make_id) if match.make_id else None  # type: ignore[attr-defined]
        model = await s.get(CatalogModel, match.model_id) if match.model_id else None  # type: ignore[attr-defined]
        gen = await s.get(CatalogGeneration, match.generation_id) if match.generation_id else None  # type: ignore[attr-defined]
    return (make.name if make else None, model.name if model else None, gen.code if gen else None)


@pytest.mark.parametrize(
    ("text", "year", "expected"),
    [
        ("Тойота Камри 70", None, ("Toyota", "Camry", "XV70")),
        ("Toyota Camry XV70 2.5 AT", None, ("Toyota", "Camry", "XV70")),
        ("Камри 2015", None, ("Toyota", "Camry", "XV50")),  # model without make, generation by year
        ("Toyota Camry VIII", None, ("Toyota", "Camry", "XV70")),
        ("Hyundai Solaris 2019", None, ("Hyundai", "Solaris", "HCr")),
        ("хендай солярис", 2014, ("Hyundai", "Solaris", "RB")),
        ("VW Polo седан 2016", None, ("Volkswagen", "Polo", "6R")),
        ("Volkswagen Polo лифтбек 2021", None, ("Volkswagen", "Polo", "CK")),
        ("Nissan X-Trail T32", None, ("Nissan", "X-Trail", "T32")),
        ("ниссан х трейл 2010", None, ("Nissan", "X-Trail", "T31")),
        ("Лада Веста 2023", None, ("Lada", "Vesta", "NG")),
        ("ВАЗ 2170 Приора", None, ("Lada", "Priora", "2170")),
        ("Toyota Land Cruiser Prado 150", None, ("Toyota", "Land Cruiser Prado", "J150")),
        ("Тойота Ленд Крузер 200", None, ("Toyota", "Land Cruiser", "J200")),
        ("Mazda CX-5 2018", None, ("Mazda", "CX-5", "KF")),
        ("Мазда 6 2014", None, ("Mazda", "6", "GJ")),
        ("BMW X5 G05", None, ("BMW", "X5", "G05")),
        ("Mercedes-Benz E-Class W213 2017", None, ("Mercedes-Benz", "E-Class", "W213")),
        ("Haval Jolion 2022", None, ("Haval", "Jolion", "A01")),
        ("Kia Sportage 2019", None, ("Kia", "Sportage", "QL")),
        ("Тойта Камри 2019", None, ("Toyota", "Camry", "XV70")),  # typo in make → fuzzy
    ],
)
async def test_normalize_titles(text: str, year: int | None, expected: tuple[str, str, str]) -> None:
    async with get_sessionmaker()() as s:
        m = await normalize_title(s, text, year)
    assert await _names(m) == expected, (text, m)


async def test_unknown_title_is_not_matched() -> None:
    async with get_sessionmaker()() as s:
        m = await normalize_title(s, "Запорожец ЗАЗ 968 1985")
    assert not m.matched
    assert m.confidence == "none"


async def test_year_contradicting_generation_is_noted() -> None:
    async with get_sessionmaker()() as s:
        m = await normalize_title(s, "Toyota Camry XV70 2012")
    assert await _names(m) == ("Toyota", "Camry", "XV50")
    assert m.notes


def test_catalog_file_is_valid() -> None:
    from app.modules.catalog.seed import SEEDS_DIR

    makes = parse_catalog((SEEDS_DIR / "catalog.txt").read_text(encoding="utf-8"))
    models = [m for mk in makes for m in mk.models]
    assert len(makes) >= 30
    assert len(models) >= 100
    for m in models:
        assert m.generations, m.name
        for g in m.generations:
            assert 1950 <= g.year_from <= 2030
            assert g.year_to is None or g.year_to >= g.year_from


def test_catalog_parse_errors_point_to_line() -> None:
    with pytest.raises(ValueError, match=r"catalog\.txt:2"):
        parse_catalog("MAKE A | А | a\nGEN broken")


async def test_geography_and_radius() -> None:
    async with get_sessionmaker()() as s:
        assert await s.scalar(select(func.count()).select_from(City)) > 1000
        moscow = await find_city(s, "мск")
        spb = await find_city(s, "Питер")
        assert moscow is not None
        assert moscow.name == "Москва"
        assert spb is not None
        assert spb.name == "Санкт-Петербург"
        # Cities within 50 km of Moscow (PostGIS geography).
        near = (
            (
                await s.execute(
                    text(
                        "SELECT name FROM cities WHERE ST_DWithin(geo, (SELECT geo FROM cities WHERE id = :id), 50000)"
                    ),
                    {"id": moscow.id},
                )
            )
            .scalars()
            .all()
        )
        assert "Химки" in near
        assert "Тула" not in near
        km = await s.scalar(
            text("SELECT ST_Distance(a.geo, b.geo) / 1000 FROM cities a, cities b WHERE a.id=:a AND b.id=:b"),
            {"a": moscow.id, "b": spb.id},
        )
        assert 620 < km < 650


async def test_catalog_api(client: Client) -> None:
    makes = (await client.get(f"{API}/catalog/makes")).json()
    toyota = next(m for m in makes if m["name"] == "Toyota")
    models = (await client.get(f"{API}/catalog/makes/{toyota['id']}/models")).json()
    camry = next(m for m in models if m["name"] == "Camry")
    gens = (await client.get(f"{API}/catalog/models/{camry['id']}/generations")).json()
    assert [g["code"] for g in gens] == ["XV50", "XV70"]
    sug = (await client.get(f"{API}/catalog/suggest", params={"q": "камри"})).json()
    assert sug[0]["label"] == "Toyota Camry"
    cities = (await client.get(f"{API}/catalog/cities", params={"q": "каз"})).json()
    assert cities[0]["name"] == "Казань"
    r = await client.post(f"{API}/catalog/normalize", json={"text": "Тойота Камри 70 2019"})
    body = r.json()
    assert body["model"]["name"] == "Camry"
    assert body["generation"]["code"] == "XV70"
    assert body["year"] == 2019
    assert len((await client.get(f"{API}/catalog/regions")).json()) == 85
