"""Pipeline step 1–3 (ТЗ 1.4): store a raw listing, normalize it, attach it to a physical vehicle."""

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import pii_hmac
from app.modules.catalog import public as catalog
from app.modules.listings.models import (
    VEHICLE_ATTRS,
    Condition,
    DuplicateCandidate,
    DuplicateStatus,
    Image,
    Listing,
    ListingSnapshot,
    ListingStatus,
    SellerType,
    Vehicle,
)
from app.modules.listings.vin import identifier_hash, mask, normalize_frame, normalize_vin
from app.modules.sources.public import RawListing, Source


@dataclass
class IngestResult:
    listing: Listing
    action: str  # created | updated | unchanged


def _hash(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()


def _choice(value: str | None, allowed: type[StrEnum], default: str) -> str:
    return value if value is not None and value in {e.value for e in allowed} else default


async def _resolve_vehicle(session: AsyncSession, listing: Listing, raw: RawListing) -> Vehicle:
    vin = normalize_vin(raw.vin)
    frame = None if vin else normalize_frame(raw.frame)
    vehicle: Vehicle | None = None
    if vin:
        vehicle = await session.scalar(select(Vehicle).where(Vehicle.vin_hash == identifier_hash("vin", vin)))
    elif frame:
        vehicle = await session.scalar(select(Vehicle).where(Vehicle.frame_hash == identifier_hash("frame", frame)))
    if vehicle is None and listing.vehicle_id:
        vehicle = await session.get(Vehicle, listing.vehicle_id)
    if vehicle is None:
        vehicle = Vehicle()
        session.add(vehicle)
    if vin:
        vehicle.vin_hash, vehicle.vin_masked = identifier_hash("vin", vin), mask(vin)
    elif frame:
        vehicle.frame_hash, vehicle.vin_masked = identifier_hash("frame", frame), mask(frame)
    vehicle.make_id, vehicle.model_id = listing.make_id or vehicle.make_id, listing.model_id or vehicle.model_id
    vehicle.generation_id = listing.generation_id or vehicle.generation_id
    vehicle.year = listing.year or vehicle.year
    if listing.mileage is not None:
        vehicle.mileage = max(listing.mileage, vehicle.mileage or 0)
    for attr in VEHICLE_ATTRS:
        if getattr(listing, attr) is not None:
            setattr(vehicle, attr, getattr(listing, attr))
    await session.flush()
    return vehicle


async def _find_possible_duplicates(session: AsyncSession, listing: Listing) -> None:
    """No VIN: flag look-alike listings (same model/year, close mileage, region, price) without merging."""
    if listing.model_id is None or listing.year is None or listing.mileage is None:
        return
    tolerance = max(2000, int(listing.mileage * 0.03))
    price = listing.price
    stmt = select(Listing).where(
        and_(
            Listing.id != listing.id,
            Listing.status == ListingStatus.ACTIVE,
            Listing.model_id == listing.model_id,
            Listing.year == listing.year,
            Listing.mileage.between(listing.mileage - tolerance, listing.mileage + tolerance),
            Listing.price.between(price * Decimal("0.85"), price * Decimal("1.15")),
            Listing.is_demo == listing.is_demo,
            Listing.owner_user_id.is_(None)
            if listing.owner_user_id is None
            else Listing.owner_user_id == listing.owner_user_id,
        )
    )
    if listing.region_id:
        stmt = stmt.where(Listing.region_id == listing.region_id)
    for other in (await session.scalars(stmt.limit(5))).all():
        if other.vehicle_id and other.vehicle_id == listing.vehicle_id:
            continue
        mileage_sim = (
            1 - abs(other.mileage - listing.mileage) / max(tolerance, 1) / 2 if other.mileage is not None else 0.5
        )
        price_sim = 1 - float(abs(other.price - price) / price) / 0.15 / 2
        same_color = 1.0 if listing.color and listing.color == other.color else 0.5
        similarity = round(min(1.0, 0.45 * mileage_sim + 0.35 * price_sim + 0.2 * same_color), 4)
        exists = await session.scalar(
            select(DuplicateCandidate.id).where(
                DuplicateCandidate.listing_id == listing.id, DuplicateCandidate.candidate_listing_id == other.id
            )
        )
        if exists is None:
            session.add(
                DuplicateCandidate(
                    listing_id=listing.id,
                    candidate_listing_id=other.id,
                    similarity=Decimal(str(similarity)),
                    signals={"mileage": other.mileage, "price": str(other.price), "color": other.color},
                )
            )
        listing.duplicate_status = DuplicateStatus.POSSIBLE


async def ingest(
    session: AsyncSession,
    source: Source,
    raw: RawListing,
    *,
    owner_user_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    now: datetime | None = None,
) -> IngestResult:
    now = now or datetime.now(UTC)
    photos_hash = _hash(raw.photos) if raw.photos else None
    content = raw.model_dump(mode="json", exclude={"extra"})
    content_hash = _hash(content)

    listing = await session.scalar(
        select(Listing).where(Listing.source_id == source.id, Listing.external_id == raw.external_id)
    )
    if listing is not None and listing.content_hash == content_hash:
        listing.last_seen_at = now
        if listing.status == ListingStatus.REMOVED and raw.status == ListingStatus.ACTIVE:
            listing.status, listing.removed_at = ListingStatus.ACTIVE, None
        return IngestResult(listing, "unchanged")

    created = listing is None
    old = (
        None
        if listing is None
        else (listing.price, listing.mileage, listing.status, listing.description, listing.photos_hash)
    )
    if listing is None:
        listing = Listing(
            source_id=source.id,
            external_id=raw.external_id,
            owner_user_id=owner_user_id,
            organization_id=organization_id,
            is_demo=source.is_demo,
            published_at=raw.published_at or now,
        )
    with session.no_autoflush:
        await _fill(session, source, raw, listing, now, content_hash, photos_hash)
    session.add(listing)
    await session.flush()
    return await _post_process(session, listing, raw, created, old, photos_hash, now)


async def _fill(
    session: AsyncSession,
    source: Source,
    raw: RawListing,
    listing: Listing,
    now: datetime,
    content_hash: str,
    photos_hash: str | None,
) -> None:

    # Normalization against the catalog.
    title = raw.title or " ".join(str(x) for x in (raw.make, raw.model, raw.generation, raw.year) if x)
    match = (
        await catalog.normalize_parts(session, raw.make, raw.model, raw.generation, raw.year)
        if raw.make or raw.model
        else await catalog.normalize_title(session, title, raw.year)
    )
    if not match.matched:
        await catalog.record_unmatched(session, "title", title or raw.external_id, {"source": source.adapter_key})
    listing.make_id, listing.model_id, listing.generation_id = match.make_id, match.model_id, match.generation_id
    listing.normalization = match.confidence
    listing.title = (title or "Без названия")[:300]
    listing.year = raw.year or match.year

    # Geography: explicit coordinates win, else the city centre.
    city = await catalog.find_city(session, raw.city) if raw.city else None
    region = None if city else (await catalog.find_region(session, raw.region) if raw.region else None)
    listing.city_id = city.id if city else None
    listing.region_id = city.region_id if city else (region.id if region else None)
    listing.lat = raw.lat if raw.lat is not None else (city.lat if city else None)
    listing.lon = raw.lon if raw.lon is not None else (city.lon if city else None)
    if raw.city and city is None:
        await catalog.record_unmatched(session, "city", raw.city, {"source": source.adapter_key})

    listing.source_url, listing.price, listing.currency = raw.source_url, raw.price, raw.currency
    listing.vat_included, listing.mileage, listing.owners_count = raw.vat_included, raw.mileage, raw.owners_count
    for attr in VEHICLE_ATTRS:
        setattr(listing, attr, getattr(raw, attr))
    listing.description = raw.description
    listing.seller_type = _choice(raw.seller_type, SellerType, SellerType.UNKNOWN)
    listing.seller_fingerprint = pii_hmac(f"{source.adapter_key}:{raw.seller_id}") if raw.seller_id else None
    listing.condition_status = _choice(raw.condition_status, Condition, Condition.UNKNOWN)
    listing.docs_status = raw.docs
    listing.raw = raw.extra
    listing.status = _choice(raw.status, ListingStatus, ListingStatus.ACTIVE)
    listing.removed_at = now if listing.status != ListingStatus.ACTIVE else None
    listing.content_hash, listing.photos_hash, listing.photo_count = content_hash, photos_hash, len(raw.photos)
    listing.last_seen_at = now


async def _post_process(
    session: AsyncSession,
    listing: Listing,
    raw: RawListing,
    created: bool,
    old: tuple[object, ...] | None,
    photos_hash: str | None,
    now: datetime,
) -> IngestResult:
    vehicle = await _resolve_vehicle(session, listing, raw)
    listing.vehicle_id = vehicle.id
    if vehicle.vin_hash or vehicle.frame_hash:
        siblings = await session.scalar(
            select(Listing.id).where(Listing.vehicle_id == vehicle.id, Listing.id != listing.id).limit(1)
        )
        listing.duplicate_status = DuplicateStatus.CONFIRMED if siblings else DuplicateStatus.UNIQUE
    else:
        await _find_possible_duplicates(session, listing)

    # Photos: replaced as a set when they change.
    if created or (old and old[4] != photos_hash):
        if not created:
            for img in (await session.scalars(select(Image).where(Image.listing_id == listing.id))).all():
                await session.delete(img)
        session.add_all(Image(listing_id=listing.id, source_url=url, sort_order=i) for i, url in enumerate(raw.photos))

    # History: one snapshot per meaningful change.
    if created:
        change = "created"
    else:
        assert old is not None
        changes = [
            name
            for name, before, after in (
                ("price", old[0], listing.price),
                ("mileage", old[1], listing.mileage),
                ("status", old[2], listing.status),
                ("description", old[3], listing.description),
                ("photos", old[4], listing.photos_hash),
            )
            if before != after
        ]
        change = changes[0] if changes else ""
    if change:
        session.add(
            ListingSnapshot(
                listing_id=listing.id,
                price=listing.price,
                mileage=listing.mileage,
                status=listing.status,
                description_hash=_hash(listing.description) if listing.description else None,
                photos_hash=photos_hash,
                change=change,
                snapshot_at=now,
            )
        )
    await session.flush()
    return IngestResult(listing, "created" if created else "updated")
