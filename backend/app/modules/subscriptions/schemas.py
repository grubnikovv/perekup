from decimal import Decimal
from typing import Any

from pydantic import BaseModel


class PlanOut(BaseModel):
    code: str
    name: str
    description: str | None
    price_month: Decimal | None
    features: dict[str, Any]
    limits: dict[str, Any]


class EntitlementsOut(BaseModel):
    plan: PlanOut
    status: str
    billing_available: bool
