from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel


class PlanOut(BaseModel):
    code: str
    name: str
    description: str | None
    price_month: Decimal | None
    price_month_yearly: Decimal | None
    features: dict[str, Any]
    limits: dict[str, Any]


class EntitlementsOut(BaseModel):
    plan: PlanOut
    status: str
    period_end: datetime | None
    billing_available: bool
