import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Numeric, SmallInteger, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.enums import check_in
from app.shared.models import Base, Timestamps, UUIDPk


class PlanCode(StrEnum):
    FREE = "FREE"
    START = "START"
    PRO = "PRO"
    BUSINESS = "BUSINESS"


class SubscriptionStatus(StrEnum):
    TRIAL = "trial"
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


ACTIVE_STATUSES = (SubscriptionStatus.TRIAL, SubscriptionStatus.ACTIVE)


class Plan(UUIDPk, Timestamps, Base):
    """Tariff plan. Features and limits are data, so the owner can change them without code (ТЗ 15.1)."""

    __tablename__ = "plans"

    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    price_month: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    # Price per month when paid for a year (shown as "≈ N ₽/мес при оплате за год").
    price_month_yearly: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    features: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    limits: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    sort_order: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class Subscription(UUIDPk, Timestamps, Base):
    __tablename__ = "subscriptions"
    __table_args__ = (
        CheckConstraint(check_in("status", SubscriptionStatus), name="status"),
        CheckConstraint("source IN ('manual', 'payment', 'trial')", name="source"),
        # At most one live subscription per user.
        Index(
            "uq_subscriptions__user_id_live",
            "user_id",
            unique=True,
            postgresql_where=text("status IN ('trial', 'active', 'past_due')"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("plans.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(16))
    source: Mapped[str] = mapped_column(String(16), default="manual")
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_test_mode: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
