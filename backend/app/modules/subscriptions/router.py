from fastapi import APIRouter

from app.core.deps import DbSession
from app.modules.auth.public import CurrentUser
from app.modules.subscriptions import service
from app.modules.subscriptions.models import Plan
from app.modules.subscriptions.schemas import EntitlementsOut, PlanOut

router = APIRouter(tags=["subscriptions"])


def _plan_out(p: Plan) -> PlanOut:
    return PlanOut(
        code=p.code,
        name=p.name,
        description=p.description,
        price_month=p.price_month,
        features=p.features,
        limits=p.limits,
    )


@router.get("/plans")
async def list_plans(session: DbSession) -> list[PlanOut]:
    return [_plan_out(p) for p in await service.list_plans(session)]


@router.get("/subscriptions/me")
async def my_subscription(user: CurrentUser, session: DbSession) -> EntitlementsOut:
    ent = await service.get_entitlements(session, user.id)
    # Payments arrive at stage 9; until then plans are assigned by an administrator.
    return EntitlementsOut(plan=_plan_out(ent.plan), status=ent.status, billing_available=False)
