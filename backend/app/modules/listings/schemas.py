import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

SortKey = Literal["published_desc", "price_asc", "price_desc", "year_desc", "mileage_asc"]


class GeoFilter(BaseModel):
    mode: Literal["russia", "regions", "radius"] = "russia"
    region_ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)
    city_id: uuid.UUID | None = None
    radius_km: int | None = Field(default=None, ge=1, le=2000)

    @model_validator(mode="after")
    def _check(self) -> "GeoFilter":
        if self.mode == "radius" and (self.city_id is None or self.radius_km is None):
            raise ValueError("Для поиска по радиусу укажите город и радиус")
        if self.mode == "regions" and not self.region_ids:
            raise ValueError("Выберите хотя бы один регион")
        return self


class SearchFilters(BaseModel):
    """All filters from ТЗ 3.2 that the data supports at stage 2 (financial filters arrive at stage 3–4)."""

    scope: Literal["market", "mine"] = "market"
    make_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)
    model_ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)
    generation_ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)
    year_from: int | None = Field(default=None, ge=1950, le=2100)
    year_to: int | None = Field(default=None, ge=1950, le=2100)
    mileage_from: int | None = Field(default=None, ge=0)
    mileage_to: int | None = Field(default=None, ge=0)
    price_from: Decimal | None = Field(default=None, ge=0)
    price_to: Decimal | None = Field(default=None, ge=0)
    body_types: list[str] = Field(default_factory=list, max_length=20)
    engine_types: list[str] = Field(default_factory=list, max_length=10)
    transmissions: list[str] = Field(default_factory=list, max_length=10)
    drivetrains: list[str] = Field(default_factory=list, max_length=10)
    steering_wheel: Literal["left", "right"] | None = None
    seller_types: list[str] = Field(default_factory=list, max_length=10)
    conditions: list[str] = Field(default_factory=list, max_length=10)
    owners_max: int | None = Field(default=None, ge=1, le=20)
    with_photos: bool = False
    fresh_hours: Literal[1, 24, 72, 168] | None = None
    geo: GeoFilter = Field(default_factory=GeoFilter)
    include_demo: bool = True


class SearchIn(BaseModel):
    filters: SearchFilters = Field(default_factory=SearchFilters)
    sort: SortKey = "published_desc"
    limit: int = Field(default=24, ge=1, le=100)
    cursor: str | None = Field(default=None, max_length=500)


class ListingCard(BaseModel):
    """List item. Fields are null when hidden by the plan (`locked`), never just hidden in the UI."""

    id: uuid.UUID
    title: str
    make: str | None
    model: str | None
    generation: str | None
    year: int | None
    mileage: int | None
    mileage_rounded: bool
    price: Decimal | None
    region: str | None
    city: str | None
    distance_km: float | None
    body_type: str | None
    engine_type: str | None
    transmission: str | None
    seller_type: str | None
    condition_status: str
    photo_count: int
    main_photo: str | None
    is_demo: bool
    is_mine: bool
    source: str
    duplicate_status: str
    published_at: datetime
    locked: bool
    locked_fields: list[str]


class SearchOut(BaseModel):
    items: list[ListingCard]
    next_cursor: str | None
    total: int
    locked_filters: list[str]
    demo_mode: bool


class PricePoint(BaseModel):
    at: datetime
    price: Decimal
    change: str


class ListingDetail(ListingCard):
    description: str | None
    source_url: str | None
    photos: list[str]
    engine_volume: Decimal | None
    power_hp: int | None
    drivetrain: str | None
    steering_wheel: str | None
    color: str | None
    owners_count: int | None
    vin_masked: str | None
    vat_included: bool | None
    price_history: list[PricePoint]
    duplicates: list[uuid.UUID]
    last_seen_at: datetime
    status: str
    normalization: str


class ManualListingIn(BaseModel):
    title: str | None = Field(default=None, max_length=300)
    make: str | None = Field(default=None, max_length=60)
    model: str | None = Field(default=None, max_length=80)
    generation: str | None = Field(default=None, max_length=60)
    year: int = Field(ge=1950, le=2100)
    mileage: int = Field(ge=0, le=3_000_000)
    price: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    city: str | None = Field(default=None, max_length=100)
    vin: str | None = Field(default=None, max_length=30)
    transmission: str | None = None
    engine_type: str | None = None
    drivetrain: str | None = None
    body_type: str | None = None
    steering_wheel: Literal["left", "right"] | None = None
    color: str | None = Field(default=None, max_length=40)
    owners_count: int | None = Field(default=None, ge=0, le=50)
    condition_status: str | None = None
    description: str | None = Field(default=None, max_length=5000)
    source_url: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _need_car(self) -> "ManualListingIn":
        if not (self.title or (self.make and self.model)):
            raise ValueError("Укажите марку и модель")
        return self


class ImportJobOut(BaseModel):
    id: uuid.UUID
    filename: str
    status: str
    total_rows: int
    created_count: int
    updated_count: int
    failed_count: int
    skipped_quota: int
    errors: list[dict[str, object]]
    created_at: datetime
    finished_at: datetime | None
