"""Plans, subscriptions and entitlements (what the user's plan allows)."""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, NotFound
from app.modules.audit_logs import public as audit
from app.modules.subscriptions.models import ACTIVE_STATUSES, Plan, PlanCode, Subscription, SubscriptionStatus

DEFAULT_PLAN = PlanCode.FREE


class PlanRequired(AppError):
    status, code, title = 402, "plan_required", "Нужен другой тариф"


class LimitReached(AppError):
    status, code, title = 402, "limit_reached", "Достигнут лимит тарифа"


@dataclass(frozen=True)
class Entitlements:
    plan: Plan
    status: str
    period_end: datetime | None = None
    features: dict[str, Any] = field(default_factory=dict)
    limits: dict[str, Any] = field(default_factory=dict)

    def has(self, feature: str) -> bool:
        return bool(self.features.get(feature))

    def limit(self, name: str, default: int = 0) -> int:
        value = self.limits.get(name, default)
        return int(value) if value is not None else default


async def list_plans(session: AsyncSession) -> list[Plan]:
    result = await session.scalars(select(Plan).where(Plan.is_active.is_(True)).order_by(Plan.sort_order))
    return list(result)


async def get_plan(session: AsyncSession, code: str) -> Plan:
    plan = await session.scalar(select(Plan).where(Plan.code == code))
    if plan is None:
        raise NotFound(f"Тариф {code} не найден")
    return plan


async def get_entitlements(session: AsyncSession, user_id: uuid.UUID) -> Entitlements:
    now = datetime.now(UTC)
    row = await session.execute(
        select(Plan, Subscription.status, Subscription.current_period_end)
        .join(Subscription, Subscription.plan_id == Plan.id)
        .where(Subscription.user_id == user_id, Subscription.status.in_([s.value for s in ACTIVE_STATUSES]))
        .where((Subscription.current_period_end.is_(None)) | (Subscription.current_period_end > now))
        .limit(1)
    )
    found = row.first()
    if found is None:
        plan = await get_plan(session, DEFAULT_PLAN)
        return Entitlements(plan=plan, status="default", features=plan.features, limits=plan.limits)
    plan, status, period_end = found
    return Entitlements(plan=plan, status=status, period_end=period_end, features=plan.features, limits=plan.limits)


async def assign_plan(
    session: AsyncSession,
    user_id: uuid.UUID,
    code: str,
    *,
    actor_id: uuid.UUID | None = None,
    period_end: datetime | None = None,
    source: str = "manual",
) -> Subscription:
    """Give a user a plan (manual assignment until payments arrive at stage 9)."""
    plan = await get_plan(session, code)
    await session.execute(
        update(Subscription)
        .where(Subscription.user_id == user_id, Subscription.status.in_(["trial", "active", "past_due"]))
        .values(status=SubscriptionStatus.CANCELLED)
    )
    sub = Subscription(
        user_id=user_id,
        plan_id=plan.id,
        status=SubscriptionStatus.ACTIVE,
        source=source,
        current_period_end=period_end,
        is_test_mode=True,
    )
    session.add(sub)
    await session.flush()
    await audit.record(
        session,
        action="subscription.assign",
        entity_type="user",
        entity_id=user_id,
        actor_id=actor_id,
        after={"plan": code, "source": source},
    )
    return sub


async def cancel_all(session: AsyncSession, user_id: uuid.UUID) -> None:
    await session.execute(
        update(Subscription)
        .where(Subscription.user_id == user_id, Subscription.status.in_(["trial", "active", "past_due"]))
        .values(status=SubscriptionStatus.CANCELLED)
    )
