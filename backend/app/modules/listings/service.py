"""Search, listing card, manual add. Plan-based redaction happens here, on the server (docs §8)."""

import base64
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import Select, and_, func, literal, or_, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.config import get_settings
from app.core.errors import AppError, NotFound
from app.modules.catalog import public as catalog
from app.modules.listings.models import DuplicateCandidate, Image, Listing, ListingSnapshot, ListingStatus, Vehicle
from app.modules.listings.schemas import (
    ListingCard,
    ListingDetail,
    ManualListingIn,
    PricePoint,
    SearchFilters,
    SearchIn,
    SearchOut,
)
from app.modules.subscriptions import public as subscriptions
from app.modules.users.public import User

FEATURE_PLATFORM_DEALS = "platform_deals"
LIMIT_OWN_CARS = "own_cars_per_month"
# Fields a plan without `platform_deals` never receives for platform-found listings.
LOCKED_FIELDS = ["mileage", "city", "description", "source_url", "seller", "vin", "price_history"]
# Filters that would let a locked user bisect hidden values.
LOCKED_FILTERS = ["mileage_from", "mileage_to", "geo.radius"]


class QuotaExceeded(AppError):
    status, code, title = 402, "limit_reached", "Достигнут лимит тарифа"


@dataclass(frozen=True)
class Viewer:
    user: User
    entitlements: subscriptions.Entitlements

    @property
    def sees_platform_deals(self) -> bool:
        return self.entitlements.has(FEATURE_PLATFORM_DEALS)


async def get_viewer(session: AsyncSession, user: User) -> Viewer:
    return Viewer(user, await subscriptions.get_entitlements(session, user.id))


def _round_mileage(m: int | None) -> int | None:
    return None if m is None else round(m / 10_000.0) * 10_000


# ---------------------------------------------------------------- query building

MakeA, ModelA, GenA, RegionA, CityA = (
    aliased(catalog.CatalogMake),
    aliased(catalog.CatalogModel),
    aliased(catalog.CatalogGeneration),
    aliased(catalog.Region),
    aliased(catalog.City),
)


def _visible(viewer: Viewer, scope: str) -> Any:
    demo_ok = get_settings().demo_mode_enabled
    if scope == "mine":
        return Listing.owner_user_id == viewer.user.id
    cond: Any = Listing.owner_user_id.is_(None)
    if not demo_ok:
        cond = and_(cond, Listing.is_demo.is_(False))
    return cond


def _apply_filters(stmt: Select[Any], f: SearchFilters, locked: bool, center: Any | None) -> Select[Any]:
    conds: list[Any] = [Listing.status == ListingStatus.ACTIVE]
    if f.make_ids:
        conds.append(Listing.make_id.in_(f.make_ids))
    if f.model_ids:
        conds.append(Listing.model_id.in_(f.model_ids))
    if f.generation_ids:
        conds.append(Listing.generation_id.in_(f.generation_ids))
    if f.year_from:
        conds.append(Listing.year >= f.year_from)
    if f.year_to:
        conds.append(Listing.year <= f.year_to)
    # Price is visible on every plan (owner decision), so price filters are always allowed.
    if f.price_from is not None:
        conds.append(Listing.price >= f.price_from)
    if f.price_to is not None:
        conds.append(Listing.price <= f.price_to)
    if not locked:
        if f.mileage_from is not None:
            conds.append(Listing.mileage >= f.mileage_from)
        if f.mileage_to is not None:
            conds.append(Listing.mileage <= f.mileage_to)
    for column, values in (
        (Listing.body_type, f.body_types),
        (Listing.engine_type, f.engine_types),
        (Listing.transmission, f.transmissions),
        (Listing.drivetrain, f.drivetrains),
        (Listing.seller_type, f.seller_types),
        (Listing.condition_status, f.conditions),
    ):
        if values:
            conds.append(column.in_(values))
    if f.steering_wheel:
        conds.append(Listing.steering_wheel == f.steering_wheel)
    if f.owners_max:
        conds.append(Listing.owners_count <= f.owners_max)
    if f.with_photos:
        conds.append(Listing.photo_count > 0)
    if f.fresh_hours:
        conds.append(Listing.published_at >= datetime.now(UTC) - timedelta(hours=f.fresh_hours))
    if not f.include_demo:
        conds.append(Listing.is_demo.is_(False))
    if f.geo.mode == "regions":
        conds.append(Listing.region_id.in_(f.geo.region_ids))
    elif f.geo.mode == "radius" and center is not None and not locked:
        conds.append(func.ST_DWithin(Listing.geo, center, (f.geo.radius_km or 0) * 1000))
    return stmt.where(and_(*conds))


_SORTS: dict[str, tuple[Any, bool]] = {
    "published_desc": (Listing.published_at, True),
    "price_asc": (Listing.price, False),
    "price_desc": (Listing.price, True),
    "year_desc": (func.coalesce(Listing.year, 0), True),
    "mileage_asc": (func.coalesce(Listing.mileage, 99_999_999), False),
}


def _encode_cursor(value: Any, listing_id: uuid.UUID) -> str:
    raw = json.dumps({"v": value.isoformat() if isinstance(value, datetime) else str(value), "id": str(listing_id)})
    return base64.urlsafe_b64encode(raw.encode()).decode()


def _decode_cursor(cursor: str, sort: str) -> tuple[Any, uuid.UUID]:
    try:
        data = json.loads(base64.urlsafe_b64decode(cursor.encode()))
        v = data["v"]
        value: Any = datetime.fromisoformat(v) if sort == "published_desc" else Decimal(v)
        if sort in ("year_desc", "mileage_asc"):
            value = int(value)
        return value, uuid.UUID(data["id"])
    except (ValueError, KeyError, TypeError) as exc:
        raise AppError("Некорректный курсор пагинации") from exc


# ---------------------------------------------------------------- serialization


def _card(row: Any, viewer: Viewer, distance_km: float | None = None) -> ListingCard:
    listing: Listing = row.Listing
    mine = listing.owner_user_id == viewer.user.id
    locked = listing.owner_user_id is None and not viewer.sees_platform_deals
    return ListingCard(
        id=listing.id,
        title=listing.title,
        make=row.make_name,
        model=row.model_name,
        generation=row.generation_name,
        year=listing.year,
        mileage=_round_mileage(listing.mileage) if locked else listing.mileage,
        mileage_rounded=locked,
        price=listing.price,
        region=row.region_name,
        city=None if locked else row.city_name,
        distance_km=None if locked else distance_km,
        body_type=listing.body_type,
        engine_type=listing.engine_type,
        transmission=listing.transmission,
        seller_type=None if locked else listing.seller_type,
        condition_status=listing.condition_status,
        photo_count=listing.photo_count,
        main_photo=row.main_photo,
        is_demo=listing.is_demo,
        is_mine=mine,
        source=row.source_name,
        duplicate_status=listing.duplicate_status,
        published_at=listing.published_at,
        locked=locked,
        locked_fields=LOCKED_FIELDS if locked else [],
    )


def _base_select(extra: list[Any] | None = None) -> Select[Any]:
    from app.modules.sources.public import Source

    main_photo = (
        select(Image.source_url)
        .where(Image.listing_id == Listing.id)
        .order_by(Image.sort_order)
        .limit(1)
        .scalar_subquery()
    )
    return (
        select(
            Listing,
            MakeA.name.label("make_name"),
            ModelA.name.label("model_name"),
            GenA.name.label("generation_name"),
            RegionA.name.label("region_name"),
            CityA.name.label("city_name"),
            Source.name.label("source_name"),
            main_photo.label("main_photo"),
            *(extra or []),
        )
        .join(Source, Source.id == Listing.source_id)
        .outerjoin(MakeA, MakeA.id == Listing.make_id)
        .outerjoin(ModelA, ModelA.id == Listing.model_id)
        .outerjoin(GenA, GenA.id == Listing.generation_id)
        .outerjoin(RegionA, RegionA.id == Listing.region_id)
        .outerjoin(CityA, CityA.id == Listing.city_id)
    )


# ---------------------------------------------------------------- public operations


async def search(session: AsyncSession, viewer: Viewer, data: SearchIn) -> SearchOut:
    f = data.filters
    locked = f.scope == "market" and not viewer.sees_platform_deals
    sort = "published_desc" if locked and data.sort == "mileage_asc" else data.sort

    center = None
    if f.geo.mode == "radius" and f.geo.city_id and not locked:
        center = select(catalog.City.geo).where(catalog.City.id == f.geo.city_id).scalar_subquery()
    distance = (func.ST_Distance(Listing.geo, center) / 1000.0).label("distance_km") if center is not None else None

    stmt = _base_select([distance] if distance is not None else None).where(_visible(viewer, f.scope))
    stmt = _apply_filters(stmt, f, locked, center)
    count_stmt = _apply_filters(
        select(func.count()).select_from(Listing).where(_visible(viewer, f.scope)), f, locked, center
    )

    key, desc = _SORTS[sort]
    if data.cursor:
        value, last_id = _decode_cursor(data.cursor, sort)
        bound = tuple_(literal(value), literal(last_id))
        cmp = tuple_(key, Listing.id) < bound if desc else tuple_(key, Listing.id) > bound
        stmt = stmt.where(cmp)
    stmt = stmt.order_by(key.desc() if desc else key.asc(), Listing.id.desc() if desc else Listing.id.asc())
    rows = (await session.execute(stmt.limit(data.limit + 1))).all()
    more = len(rows) > data.limit
    rows = rows[: data.limit]
    next_cursor = None
    if more and rows:
        last = rows[-1].Listing
        value = {
            "published_desc": last.published_at,
            "price_asc": last.price,
            "price_desc": last.price,
            "year_desc": last.year or 0,
            "mileage_asc": last.mileage if last.mileage is not None else 99_999_999,
        }[sort]
        next_cursor = _encode_cursor(value, last.id)
    return SearchOut(
        items=[
            _card(r, viewer, float(r.distance_km) if distance is not None and r.distance_km is not None else None)
            for r in rows
        ],
        next_cursor=next_cursor,
        total=int(await session.scalar(count_stmt) or 0),
        locked_filters=LOCKED_FILTERS if locked else [],
        demo_mode=get_settings().demo_mode_enabled,
    )


async def _load_visible(session: AsyncSession, viewer: Viewer, listing_id: uuid.UUID) -> Any:
    row = (
        await session.execute(
            _base_select().where(
                Listing.id == listing_id,
                or_(_visible(viewer, "market"), _visible(viewer, "mine")),
            )
        )
    ).first()
    if row is None:
        raise NotFound("Объявление не найдено")
    return row


async def detail(session: AsyncSession, viewer: Viewer, listing_id: uuid.UUID) -> ListingDetail:
    row = await _load_visible(session, viewer, listing_id)
    listing: Listing = row.Listing
    card = _card(row, viewer)
    locked = card.locked
    history: list[PricePoint] = []
    duplicates: list[uuid.UUID] = []
    vin_masked = None
    # Photos are visible on every plan (owner decision); contacts and history are not.
    photos: list[str] = [
        u
        for u in await session.scalars(
            select(Image.source_url).where(Image.listing_id == listing.id).order_by(Image.sort_order)
        )
        if u
    ]
    if not locked:
        history = [
            PricePoint(at=s.snapshot_at, price=s.price, change=s.change)
            for s in await session.scalars(
                select(ListingSnapshot)
                .where(ListingSnapshot.listing_id == listing.id)
                .order_by(ListingSnapshot.snapshot_at)
            )
        ]
        if listing.vehicle_id:
            vehicle = await session.get(Vehicle, listing.vehicle_id)
            vin_masked = vehicle.vin_masked if vehicle else None
            same_vehicle = await session.scalars(
                select(Listing.id).where(Listing.vehicle_id == listing.vehicle_id, Listing.id != listing.id)
            )
            duplicates.extend(same_vehicle)
        duplicates.extend(
            await session.scalars(
                select(DuplicateCandidate.candidate_listing_id).where(DuplicateCandidate.listing_id == listing.id)
            )
        )
    return ListingDetail(
        **card.model_dump(),
        description=None if locked else listing.description,
        source_url=None if locked else listing.source_url,
        photos=photos,
        engine_volume=listing.engine_volume,
        power_hp=listing.power_hp,
        drivetrain=listing.drivetrain,
        steering_wheel=listing.steering_wheel,
        color=listing.color,
        owners_count=listing.owners_count,
        vin_masked=vin_masked,
        vat_included=listing.vat_included,
        price_history=history,
        duplicates=list(dict.fromkeys(duplicates)),
        last_seen_at=listing.last_seen_at,
        status=listing.status,
        normalization=listing.normalization,
    )


async def own_cars_left(session: AsyncSession, viewer: Viewer) -> int | None:
    """How many of the user's own cars can still be added this month (None = unlimited)."""
    limit = viewer.entitlements.limits.get(LIMIT_OWN_CARS)
    if limit is None:
        return None
    month_start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    used = await session.scalar(
        select(func.count())
        .select_from(Listing)
        .where(Listing.owner_user_id == viewer.user.id, Listing.created_at >= month_start)
    )
    return max(0, int(limit) - int(used or 0))


async def add_manual(session: AsyncSession, viewer: Viewer, data: ManualListingIn) -> ListingDetail:
    from app.modules.listings.ingest import ingest
    from app.modules.sources.public import RawListing, get_source

    left = await own_cars_left(session, viewer)
    if left is not None and left <= 0:
        raise QuotaExceeded(
            f"На тарифе «{viewer.entitlements.plan.name}» можно разобрать "
            f"{viewer.entitlements.limits.get(LIMIT_OWN_CARS)} своих машин в месяц"
        )
    source = await get_source(session, "manual")
    raw = RawListing(external_id=str(uuid.uuid4()), **data.model_dump(exclude_none=True))
    res = await ingest(session, source, raw, owner_user_id=viewer.user.id)
    return await detail(session, viewer, res.listing.id)


async def archive_own(session: AsyncSession, viewer: Viewer, listing_id: uuid.UUID) -> None:
    listing = await session.get(Listing, listing_id)
    if listing is None or listing.owner_user_id != viewer.user.id:
        raise NotFound("Объявление не найдено")
    listing.status, listing.removed_at = ListingStatus.ARCHIVED, datetime.now(UTC)
