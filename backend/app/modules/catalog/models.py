import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, Numeric, SmallInteger, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.geo import Geography, geo_point_computed
from app.shared.models import Base, Timestamps, UUIDPk


class CatalogMake(UUIDPk, Timestamps, Base):
    __tablename__ = "catalog_makes"

    name: Mapped[str] = mapped_column(String(100))
    name_ru: Mapped[str | None] = mapped_column(String(100))
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    aliases: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    sort_order: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")


class CatalogModel(UUIDPk, Timestamps, Base):
    __tablename__ = "catalog_models"
    __table_args__ = (UniqueConstraint("make_id", "slug"),)

    make_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("catalog_makes.id", ondelete="RESTRICT"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    name_ru: Mapped[str | None] = mapped_column(String(100))
    slug: Mapped[str] = mapped_column(String(100))
    body_type: Mapped[str | None] = mapped_column(String(32))
    aliases: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")


class CatalogGeneration(UUIDPk, Timestamps, Base):
    __tablename__ = "catalog_generations"
    __table_args__ = (UniqueConstraint("model_id", "code"),)

    model_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("catalog_models.id", ondelete="RESTRICT"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    code: Mapped[str] = mapped_column(String(50))
    year_from: Mapped[int] = mapped_column(SmallInteger)
    year_to: Mapped[int | None] = mapped_column(SmallInteger)
    aliases: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")


class CatalogAlias(UUIDPk, Base):
    """Flat index of normalized aliases used by the normalizer (rebuilt from the catalog on seeding)."""

    __tablename__ = "catalog_aliases"
    __table_args__ = (
        UniqueConstraint("entity_type", "entity_id", "alias_normalized"),
        Index("ix_catalog_aliases__alias", "alias_normalized"),
    )

    entity_type: Mapped[str] = mapped_column(String(16))  # make | model | generation
    entity_id: Mapped[uuid.UUID]
    alias_normalized: Mapped[str] = mapped_column(String(120))
    source: Mapped[str] = mapped_column(String(16), default="manual")


class CatalogUnmatched(UUIDPk, Timestamps, Base):
    """Queue of raw values the normalizer could not match: the admin turns them into aliases."""

    __tablename__ = "catalog_unmatched"
    __table_args__ = (UniqueConstraint("kind", "value_normalized"),)

    kind: Mapped[str] = mapped_column(String(16))  # make | model | generation | city | title
    raw_value: Mapped[str] = mapped_column(String(300))
    value_normalized: Mapped[str] = mapped_column(String(300))
    context: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    occurrences: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Region(UUIDPk, Base):
    __tablename__ = "regions"

    code: Mapped[str] = mapped_column(String(3), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    federal_district: Mapped[str] = mapped_column(String(50))
    utc_offset: Mapped[str] = mapped_column(String(10))


class City(UUIDPk, Base):
    __tablename__ = "cities"
    __table_args__ = (Index("ix_cities__geo", "geo", postgresql_using="gist"),)

    region_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("regions.id", ondelete="RESTRICT"), index=True)
    name: Mapped[str] = mapped_column(String(150), index=True)
    fias_id: Mapped[str | None] = mapped_column(String(36), unique=True)
    population: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    lat: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    lon: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    geo: Mapped[Any] = mapped_column(Geography(), geo_point_computed())
