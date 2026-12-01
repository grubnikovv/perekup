import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.enums import check_in
from app.shared.geo import Geography, geo_point_computed
from app.shared.models import Base, CreatedAt, Timestamps, UUIDPk


class SellerType(StrEnum):
    OWNER = "owner"
    PROBABLE_RESELLER = "probable_reseller"
    DEALER = "dealer"
    LEGAL_ENTITY = "legal_entity"
    LEASING = "leasing"
    AUCTION = "auction"
    UNKNOWN = "unknown"


class Condition(StrEnum):
    NO_DAMAGE = "no_damage"
    COSMETIC = "cosmetic"
    ACCIDENT = "accident"
    NEEDS_REPAIR = "needs_repair"
    UNKNOWN = "unknown"


class ListingStatus(StrEnum):
    ACTIVE = "active"
    REMOVED = "removed"
    SOLD = "sold"
    ARCHIVED = "archived"


class DuplicateStatus(StrEnum):
    UNIQUE = "unique"
    CONFIRMED = "confirmed_duplicate"
    POSSIBLE = "possible_duplicate"


VEHICLE_ATTRS = (
    "engine_type",
    "engine_volume",
    "power_hp",
    "transmission",
    "drivetrain",
    "body_type",
    "steering_wheel",
    "color",
)


class Vehicle(UUIDPk, Timestamps, Base):
    """A physical car. Several listings (sites, re-posts) can point to one vehicle."""

    __tablename__ = "vehicles"
    __table_args__ = (
        Index("uq_vehicles__vin_hash", "vin_hash", unique=True, postgresql_where=text("vin_hash IS NOT NULL")),
        Index("uq_vehicles__frame_hash", "frame_hash", unique=True, postgresql_where=text("frame_hash IS NOT NULL")),
        Index("ix_vehicles__model_year", "model_id", "generation_id", "year"),
    )

    make_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("catalog_makes.id", ondelete="RESTRICT"))
    model_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("catalog_models.id", ondelete="RESTRICT"))
    generation_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("catalog_generations.id", ondelete="RESTRICT"))
    year: Mapped[int | None] = mapped_column(SmallInteger)
    mileage: Mapped[int | None] = mapped_column(Integer)
    engine_type: Mapped[str | None] = mapped_column(String(20))
    engine_volume: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    power_hp: Mapped[int | None] = mapped_column(SmallInteger)
    transmission: Mapped[str | None] = mapped_column(String(20))
    drivetrain: Mapped[str | None] = mapped_column(String(20))
    body_type: Mapped[str | None] = mapped_column(String(32))
    steering_wheel: Mapped[str | None] = mapped_column(String(10))
    color: Mapped[str | None] = mapped_column(String(40))
    vin_hash: Mapped[str | None] = mapped_column(String(64))
    frame_hash: Mapped[str | None] = mapped_column(String(64))
    vin_masked: Mapped[str | None] = mapped_column(String(32))


class Listing(UUIDPk, Timestamps, Base):
    __tablename__ = "listings"
    __table_args__ = (
        UniqueConstraint("source_id", "external_id"),
        CheckConstraint("price > 0", name="price_positive"),
        CheckConstraint(check_in("seller_type", SellerType), name="seller_type"),
        CheckConstraint(check_in("condition_status", Condition), name="condition_status"),
        CheckConstraint(check_in("status", ListingStatus), name="status"),
        CheckConstraint(check_in("duplicate_status", DuplicateStatus), name="duplicate_status"),
        Index("ix_listings__geo", "geo", postgresql_using="gist"),
        Index("ix_listings__search", "model_id", "year", "price", postgresql_where=text("status = 'active'")),
        Index("ix_listings__make_year", "make_id", "year", postgresql_where=text("status = 'active'")),
        Index("ix_listings__published", "published_at", "id", postgresql_where=text("status = 'active'")),
        Index("ix_listings__region_published", "region_id", "published_at"),
        Index("ix_listings__owner", "owner_user_id", postgresql_where=text("owner_user_id IS NOT NULL")),
    )

    vehicle_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("vehicles.id", ondelete="SET NULL"), index=True)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sources.id", ondelete="RESTRICT"))
    external_id: Mapped[str] = mapped_column(String(200))
    source_url: Mapped[str | None] = mapped_column(Text)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    # Private listings (CSV import, manual add) belong to a user and optionally their organization.
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    organization_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizations.id", ondelete="SET NULL"))

    title: Mapped[str] = mapped_column(String(300))
    price: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3), default="RUB", server_default="RUB")
    vat_included: Mapped[bool | None] = mapped_column(Boolean)

    make_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("catalog_makes.id", ondelete="RESTRICT"))
    model_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("catalog_models.id", ondelete="RESTRICT"))
    generation_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("catalog_generations.id", ondelete="RESTRICT"))
    normalization: Mapped[str] = mapped_column(String(16), default="none", server_default="none")
    year: Mapped[int | None] = mapped_column(SmallInteger)
    mileage: Mapped[int | None] = mapped_column(Integer)
    engine_type: Mapped[str | None] = mapped_column(String(20))
    engine_volume: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    power_hp: Mapped[int | None] = mapped_column(SmallInteger)
    transmission: Mapped[str | None] = mapped_column(String(20))
    drivetrain: Mapped[str | None] = mapped_column(String(20))
    body_type: Mapped[str | None] = mapped_column(String(32))
    steering_wheel: Mapped[str | None] = mapped_column(String(10))
    color: Mapped[str | None] = mapped_column(String(40))
    owners_count: Mapped[int | None] = mapped_column(SmallInteger)
    docs_status: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")

    region_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("regions.id", ondelete="RESTRICT"))
    city_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cities.id", ondelete="RESTRICT"))
    lat: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    lon: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    geo: Mapped[Any] = mapped_column(Geography(), geo_point_computed(), nullable=True)

    description: Mapped[str | None] = mapped_column(Text)
    seller_type: Mapped[str] = mapped_column(String(20), default=SellerType.UNKNOWN)
    seller_fingerprint: Mapped[str | None] = mapped_column(String(64), index=True)
    condition_status: Mapped[str] = mapped_column(String(16), default=Condition.UNKNOWN)
    duplicate_status: Mapped[str] = mapped_column(String(24), default=DuplicateStatus.UNIQUE)
    raw: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    content_hash: Mapped[str] = mapped_column(String(64))
    photos_hash: Mapped[str | None] = mapped_column(String(64))
    photo_count: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")

    status: Mapped[str] = mapped_column(String(16), default=ListingStatus.ACTIVE)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ListingSnapshot(UUIDPk, Base):
    """Written only when something meaningful changes: the price history and the liquidity signal."""

    __tablename__ = "listing_snapshots"
    __table_args__ = (Index("ix_listing_snapshots__listing_time", "listing_id", "snapshot_at"),)

    listing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"))
    price: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    mileage: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16))
    description_hash: Mapped[str | None] = mapped_column(String(64))
    photos_hash: Mapped[str | None] = mapped_column(String(64))
    change: Mapped[str] = mapped_column(String(32))  # created | price | mileage | status | description | photos
    snapshot_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Image(UUIDPk, CreatedAt, Base):
    __tablename__ = "images"
    __table_args__ = (Index("ix_images__listing_order", "listing_id", "sort_order"),)

    listing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"))
    source_url: Mapped[str | None] = mapped_column(Text)
    storage_key: Mapped[str | None] = mapped_column(String(300))
    sort_order: Mapped[int] = mapped_column(SmallInteger, default=0)
    image_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    perceptual_hash: Mapped[int | None] = mapped_column(BigInteger, index=True)
    meta: Mapped[dict[str, Any]] = mapped_column("metadata", JSONB, default=dict, server_default="{}")


class DuplicateCandidate(UUIDPk, CreatedAt, Base):
    __tablename__ = "listing_duplicate_candidates"
    __table_args__ = (UniqueConstraint("listing_id", "candidate_listing_id"),)

    listing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"))
    candidate_listing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"))
    similarity: Mapped[Decimal] = mapped_column(Numeric(5, 4))
    signals: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    resolution: Mapped[str] = mapped_column(String(16), default="pending")


class ImportJob(UUIDPk, Timestamps, Base):
    """A user's CSV/XLSX upload. Rows go into the user's private listings."""

    __tablename__ = "import_jobs"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued | running | done | failed
    total_rows: Mapped[int] = mapped_column(Integer, default=0)
    created_count: Mapped[int] = mapped_column(Integer, default=0)
    updated_count: Mapped[int] = mapped_column(Integer, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    skipped_quota: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, server_default="[]")
    file_key: Mapped[str | None] = mapped_column(String(300))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
