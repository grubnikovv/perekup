"""What every Source Adapter returns. Sources differ; the pipeline sees only this shape."""

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.core.money import money


class RawListing(BaseModel):
    external_id: str = Field(min_length=1, max_length=200)
    source_url: str | None = None
    title: str | None = Field(default=None, max_length=300)
    make: str | None = None
    model: str | None = None
    generation: str | None = None
    year: int | None = Field(default=None, ge=1950, le=2100)
    mileage: int | None = Field(default=None, ge=0, le=3_000_000)
    price: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    currency: str = "RUB"
    vat_included: bool | None = None
    engine_type: str | None = None
    engine_volume: Decimal | None = Field(default=None, ge=0, le=20, max_digits=4, decimal_places=1)
    power_hp: int | None = Field(default=None, ge=1, le=2000)
    transmission: str | None = None
    drivetrain: str | None = None
    body_type: str | None = None
    steering_wheel: str | None = None
    color: str | None = None
    owners_count: int | None = Field(default=None, ge=0, le=50)
    vin: str | None = None
    frame: str | None = None
    region: str | None = None
    city: str | None = None
    lat: Decimal | None = Field(default=None, ge=-90, le=90)
    lon: Decimal | None = Field(default=None, ge=-180, le=180)
    description: str | None = Field(default=None, max_length=20_000)
    seller_type: str | None = None
    seller_id: str | None = None  # stored only as an HMAC fingerprint
    condition_status: str | None = None
    photos: list[str] = Field(default_factory=list, max_length=60)
    published_at: datetime | None = None
    status: str = "active"
    docs: dict[str, Any] = Field(default_factory=dict)
    extra: dict[str, Any] = Field(default_factory=dict)

    @field_validator("price", mode="before")
    @classmethod
    def _no_float(cls, v: object) -> object:
        # Money must never pass through float (ТЗ 17).
        return str(v) if isinstance(v, float) else v

    @field_validator("price", mode="after")
    @classmethod
    def _kopecks(cls, v: Decimal) -> Decimal:
        return money(v)
