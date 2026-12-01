from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.core.db import get_sessionmaker
from app.modules.listings.ingest import ingest
from app.modules.listings.models import DuplicateCandidate, Listing, ListingSnapshot, Vehicle
from app.modules.sources.adapters.demo import generate
from app.modules.sources.adapters.torgi import parse_lot
from app.modules.sources.contract import RawListing
from app.modules.sources.models import Source
from app.modules.sources.registry import ADAPTERS, get_source
from app.modules.sources.sync import run_sync


def raw(**kw: object) -> RawListing:
    base: dict[str, object] = {
        "external_id": "x1",
        "make": "Toyota",
        "model": "Camry",
        "year": 2019,
        "mileage": 80000,
        "price": Decimal("2500000"),
        "city": "Казань",
    }
    base.update(kw)
    return RawListing.model_validate(base)


async def _source(key: str) -> Source:
    async with get_sessionmaker()() as s:
        return await get_source(s, key)


async def test_create_normalizes_and_snapshots() -> None:
    src = await _source("manual")
    async with get_sessionmaker()() as s:
        res = await ingest(s, src, raw())
        await s.commit()
        lst = res.listing
        assert res.action == "created"
        assert lst.model_id is not None
        assert lst.generation_id is not None
        assert lst.city_id is not None
        assert lst.lat is not None
        assert lst.vehicle_id is not None
        snaps = (await s.scalars(select(ListingSnapshot).where(ListingSnapshot.listing_id == lst.id))).all()
        assert [x.change for x in snaps] == ["created"]


async def test_same_content_is_unchanged_and_price_drop_is_recorded() -> None:
    src = await _source("manual")
    async with get_sessionmaker()() as s:
        first = await ingest(s, src, raw())
        assert (await ingest(s, src, raw())).action == "unchanged"
        res = await ingest(s, src, raw(price=Decimal("2350000")))
        assert res.action == "updated"
        await s.commit()
        changes = (
            await s.scalars(
                select(ListingSnapshot.change)
                .where(ListingSnapshot.listing_id == first.listing.id)
                .order_by(ListingSnapshot.snapshot_at)
            )
        ).all()
        assert changes == ["created", "price"]
        prices = (
            await s.scalars(select(ListingSnapshot.price).where(ListingSnapshot.listing_id == first.listing.id))
        ).all()
        assert sorted(prices) == [Decimal("2350000.00"), Decimal("2500000.00")]


async def test_vin_links_listings_from_different_sources_to_one_vehicle() -> None:
    manual, imp = await _source("manual"), await _source("import")
    async with get_sessionmaker()() as s:
        a = await ingest(s, manual, raw(external_id="a", vin="XW7BF4FK10S123456"))
        # Same VIN typed with Cyrillic look-alike letters and spaces on another site.
        b = await ingest(s, imp, raw(external_id="b", vin="ХW7ВF4FК10S 123456", price=Decimal("2490000")))
        await s.commit()
        assert a.listing.vehicle_id == b.listing.vehicle_id
        assert b.listing.duplicate_status == "confirmed_duplicate"
        vehicle = await s.get(Vehicle, a.listing.vehicle_id)
        assert vehicle is not None
        assert vehicle.vin_masked == "XW7BF********3456"
        assert "XW7BF4FK10S123456" not in (vehicle.vin_hash or "")


async def test_lookalike_without_vin_is_only_flagged() -> None:
    manual, imp = await _source("manual"), await _source("import")
    async with get_sessionmaker()() as s:
        a = await ingest(s, manual, raw(external_id="p1", color="белый"))
        b = await ingest(s, imp, raw(external_id="p2", mileage=81000, price=Decimal("2450000"), color="белый"))
        await s.commit()
        assert a.listing.vehicle_id != b.listing.vehicle_id  # never merged without a reliable identifier
        assert b.listing.duplicate_status == "possible_duplicate"
        cand = await s.scalar(select(DuplicateCandidate).where(DuplicateCandidate.listing_id == b.listing.id))
        assert cand is not None
        assert cand.candidate_listing_id == a.listing.id
        assert Decimal("0.5") < cand.similarity <= 1


async def test_unknown_model_is_kept_and_queued_for_admin() -> None:
    src = await _source("manual")
    async with get_sessionmaker()() as s:
        res = await ingest(s, src, raw(external_id="u", make=None, model=None, title="Москвич 412 1980", year=1980))
        await s.commit()
        assert res.listing.model_id is None
        assert res.listing.normalization == "none"
        from app.modules.catalog.models import CatalogUnmatched

        assert await s.scalar(select(func.count()).select_from(CatalogUnmatched)) == 1


def test_float_price_never_used() -> None:
    # Sources sometimes send floats: they go through str(), and fractions of a kopeck are rejected.
    assert raw(price=1450000.0).price == Decimal("1450000.00")
    with pytest.raises(ValueError):
        raw(price=0.1 + 0.2)
    with pytest.raises(ValueError):
        raw(price=0)


async def test_demo_sync_and_snapshot_removal(monkeypatch: pytest.MonkeyPatch) -> None:
    async with get_sessionmaker()() as s:
        job = await run_sync(s, "demo", triggered_by="admin")
        await s.commit()
        assert job.status == "succeeded"
        assert job.created_count == job.received_count == 400
        total = await s.scalar(select(func.count()).select_from(Listing).where(Listing.is_demo.is_(True)))
        normalized = await s.scalar(select(func.count()).select_from(Listing).where(Listing.generation_id.is_not(None)))
        assert total == 400
        assert normalized == 400

    # Next sync returns fewer cars: the missing ones are marked removed (full snapshot source).
    items = generate()[:390]

    async def fewer(self: object, since: object) -> AsyncIterator[RawListing]:
        for i in items:
            yield i

    monkeypatch.setattr(type(ADAPTERS["demo"]), "fetch", fewer)
    async with get_sessionmaker()() as s:
        job = await run_sync(s, "demo")
        await s.commit()
        assert job.unchanged_count == 390
        assert job.dropped_count == 10


async def test_bad_record_does_not_stop_sync(monkeypatch: pytest.MonkeyPatch) -> None:
    good = [raw(external_id=f"g{i}", mileage=10000 * (i + 1)) for i in range(3)]

    async def mixed(self: object, since: object) -> AsyncIterator[RawListing]:
        yield good[0]
        yield raw(external_id="bad", city="Казань", year=2019, engine_type="x" * 50)  # too long for the column
        yield good[1]
        yield good[2]

    monkeypatch.setattr(type(ADAPTERS["demo"]), "fetch", mixed)
    async with get_sessionmaker()() as s:
        job = await run_sync(s, "demo")
        await s.commit()
    assert job.status == "partially_failed"
    assert job.created_count == 3
    assert job.error_count == 1
    assert job.errors[0]["external_id"] == "bad"


async def test_unconfigured_source_reports_honestly() -> None:
    async with get_sessionmaker()() as s:
        job = await run_sync(s, "torgi_gov")
        src = await get_source(s, "torgi_gov")
        await s.commit()
    assert job.status == "failed"
    assert "не подключён" in job.errors[0]["error"]
    assert src.status == "not_configured"


def test_torgi_lot_parsing() -> None:
    lot = {
        "id": "21000012345000000001_1",
        "lotName": "Легковой автомобиль Тойота Камри, 2018 г.в., VIN XW7BF4FK10S123456",
        "lotDescription": "Пробег 120 000 км. Автомобиль на ходу.",
        "priceMin": 1450000.0,
        "subjectRFName": "Республика Татарстан",
        "firstVersionPublicationDate": "2026-11-20T10:00:00.000Z",
        "biddEndTime": "2026-12-20T10:00:00.000Z",
        "characteristics": [],
        "lotImages": [],
    }
    item = parse_lot(lot)
    assert item is not None
    assert item.year == 2018
    assert item.mileage == 120000
    assert item.vin == "XW7BF4FK10S123456"
    assert item.price == Decimal("1450000.00")
    assert item.source_url
    assert item.source_url.endswith("21000012345000000001_1")
    assert item.extra["bidd_end"] == "2026-12-20T10:00:00.000Z"
    assert parse_lot({"id": "x", "lotName": "Квартира"}) is None  # no price → skipped
    assert item.published_at == datetime(2026, 11, 20, 10, tzinfo=UTC) + timedelta(0)
