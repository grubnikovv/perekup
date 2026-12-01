"""Owner/administrator tools. Every action is written to the audit log."""

from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.deps import DbSession
from app.core.errors import NotFound
from app.modules.auth.public import AdminUser
from app.modules.subscriptions import public as subscriptions
from app.modules.users.public import find_user

router = APIRouter(prefix="/admin", tags=["admin"])


class AdminUserOut(BaseModel):
    public_id: int
    email: str
    full_name: str | None
    status: str
    plan_code: str
    plan_name: str
    plan_status: str
    plan_until: datetime | None


class GrantPlanIn(BaseModel):
    user: str = Field(min_length=3, max_length=320, description="ID пользователя (например 4829137) или email")
    plan: Literal["FREE", "START", "PRO", "BUSINESS"]
    days: int | None = Field(default=None, ge=1, le=3650, description="Срок в днях; пусто — бессрочно")


async def _out(session: DbSession, query: str) -> AdminUserOut:
    user = await find_user(session, query)
    if user is None:
        raise NotFound("Пользователь с таким ID или email не найден")
    ent = await subscriptions.get_entitlements(session, user.id)
    return AdminUserOut(
        public_id=user.public_id,
        email=user.email,
        full_name=user.full_name,
        status=user.status,
        plan_code=ent.plan.code,
        plan_name=ent.plan.name,
        plan_status=ent.status,
        plan_until=ent.period_end,
    )


@router.get("/users/lookup")
async def lookup_user(q: str, _: AdminUser, session: DbSession) -> AdminUserOut:
    return await _out(session, q)


@router.post("/users/plan")
async def grant_plan(data: GrantPlanIn, admin: AdminUser, session: DbSession) -> AdminUserOut:
    user = await find_user(session, data.user)
    if user is None:
        raise NotFound("Пользователь с таким ID или email не найден")
    period_end = datetime.now(UTC) + timedelta(days=data.days) if data.days else None
    await subscriptions.assign_plan(session, user.id, data.plan, actor_id=admin.id, period_end=period_end)
    return await _out(session, str(user.public_id))
