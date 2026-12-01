"""Organizations, members and invitations with role checks (object-level authorization)."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.core.security import hash_token, new_opaque_token
from app.modules.audit_logs import public as audit
from app.modules.notifications import public as notifications
from app.modules.organizations.models import (
    ROLE_RANK,
    Organization,
    OrganizationInvite,
    OrganizationMember,
    OrgRole,
)
from app.modules.organizations.schemas import InviteIn, MemberOut, OrganizationOut
from app.modules.subscriptions import public as subscriptions
from app.modules.users.public import User


class InvalidInvite(AppError):
    status, code, title = 400, "invalid_invite", "Приглашение недействительно или устарело"


def _now() -> datetime:
    return datetime.now(UTC)


def _rank(role: str) -> int:
    return ROLE_RANK[OrgRole(role)]


async def get_membership(session: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID) -> OrganizationMember:
    """Returns the caller's membership or 404, so non-members cannot even learn the organization exists."""
    member = await session.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org_id, OrganizationMember.user_id == user_id
        )
    )
    if member is None:
        raise NotFound("Организация не найдена")
    return member


def require_role(member: OrganizationMember, minimum: OrgRole) -> None:
    if _rank(member.role) < ROLE_RANK[minimum]:
        raise Forbidden("Недостаточно прав в организации")


async def _seats_used(session: AsyncSession, org_id: uuid.UUID, *, include_pending: bool) -> int:
    members = await session.scalar(
        select(func.count()).select_from(OrganizationMember).where(OrganizationMember.organization_id == org_id)
    )
    pending = 0
    if include_pending:
        pending = (
            await session.scalar(
                select(func.count())
                .select_from(OrganizationInvite)
                .where(
                    OrganizationInvite.organization_id == org_id,
                    OrganizationInvite.accepted_at.is_(None),
                    OrganizationInvite.revoked_at.is_(None),
                    OrganizationInvite.expires_at > _now(),
                )
            )
            or 0
        )
    return int(members or 0) + int(pending)


async def _owner_entitlements(session: AsyncSession, org: Organization) -> subscriptions.Entitlements:
    """The team runs on its owner's plan: seats and the team feature come from there."""
    return await subscriptions.get_entitlements(session, org.owner_id)


async def _out(session: AsyncSession, org: Organization, role: str) -> OrganizationOut:
    ent = await _owner_entitlements(session, org)
    return OrganizationOut(
        id=org.id,
        name=org.name,
        owner_id=org.owner_id,
        my_role=role,
        created_at=org.created_at,
        plan_active=ent.has(subscriptions.FEATURE_TEAMS),
        seats_limit=ent.limit(subscriptions.LIMIT_SEATS, 1),
        seats_used=await _seats_used(session, org.id, include_pending=True),
    )


async def _require_team_plan(session: AsyncSession, org: Organization) -> subscriptions.Entitlements:
    ent = await _owner_entitlements(session, org)
    if not ent.has(subscriptions.FEATURE_TEAMS):
        raise subscriptions.PlanRequired(
            "У владельца команды нет тарифа «Бизнес»: добавлять новых участников сейчас нельзя. "
            "Данные команды сохранены."
        )
    return ent


async def create(session: AsyncSession, user: User, name: str) -> OrganizationOut:
    ent = await subscriptions.get_entitlements(session, user.id)
    if not ent.has(subscriptions.FEATURE_TEAMS):
        raise subscriptions.PlanRequired("Команды доступны на тарифе «Бизнес»")
    org = Organization(name=name.strip(), owner_id=user.id)
    session.add(org)
    await session.flush()
    session.add(OrganizationMember(organization_id=org.id, user_id=user.id, role=OrgRole.OWNER, joined_at=_now()))
    await audit.record(
        session,
        action="organization.create",
        entity_type="organization",
        entity_id=org.id,
        actor_id=user.id,
        after={"name": org.name},
    )
    return await _out(session, org, OrgRole.OWNER)


async def list_for_user(session: AsyncSession, user_id: uuid.UUID) -> list[OrganizationOut]:
    rows = await session.execute(
        select(Organization, OrganizationMember.role)
        .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
        .where(OrganizationMember.user_id == user_id)
        .order_by(Organization.created_at)
    )
    return [await _out(session, org, role) for org, role in rows.tuples()]


async def get(session: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID) -> OrganizationOut:
    member = await get_membership(session, org_id, user_id)
    org = await session.get(Organization, org_id)
    assert org is not None
    return await _out(session, org, member.role)


async def rename(session: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID, name: str) -> OrganizationOut:
    member = await get_membership(session, org_id, user_id)
    require_role(member, OrgRole.ADMIN)
    org = await session.get(Organization, org_id)
    assert org is not None
    before = {"name": org.name}
    org.name = name.strip()
    await audit.record(
        session,
        action="organization.rename",
        entity_type="organization",
        entity_id=org.id,
        actor_id=user_id,
        before=before,
        after={"name": org.name},
    )
    return await _out(session, org, member.role)


async def delete_organization(session: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID) -> None:
    member = await get_membership(session, org_id, user_id)
    require_role(member, OrgRole.OWNER)
    org = await session.get(Organization, org_id)
    assert org is not None
    await audit.record(
        session,
        action="organization.delete",
        entity_type="organization",
        entity_id=org.id,
        actor_id=user_id,
        before={"name": org.name},
    )
    await session.delete(org)


async def list_members(session: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID) -> list[MemberOut]:
    await get_membership(session, org_id, user_id)
    rows = await session.execute(
        select(OrganizationMember, User)
        .join(User, User.id == OrganizationMember.user_id)
        .where(OrganizationMember.organization_id == org_id)
        .order_by(OrganizationMember.joined_at)
    )
    return [
        MemberOut(user_id=u.id, email=u.email, full_name=u.full_name, role=m.role, joined_at=m.joined_at)
        for m, u in rows.tuples()
    ]


def _check_can_manage(actor: OrganizationMember, target: OrganizationMember) -> None:
    require_role(actor, OrgRole.ADMIN)
    if target.role == OrgRole.OWNER:
        raise Forbidden("Нельзя изменить владельца организации")
    if actor.role != OrgRole.OWNER and _rank(target.role) >= _rank(actor.role):
        raise Forbidden("Администратор может управлять только участниками и наблюдателями")


async def change_role(
    session: AsyncSession, org_id: uuid.UUID, actor_id: uuid.UUID, target_user_id: uuid.UUID, role: str
) -> None:
    actor = await get_membership(session, org_id, actor_id)
    if actor_id == target_user_id:
        raise Forbidden("Нельзя изменить собственную роль")
    target = await get_membership(session, org_id, target_user_id)
    _check_can_manage(actor, target)
    if actor.role != OrgRole.OWNER and role == OrgRole.ADMIN:
        raise Forbidden("Назначать администраторов может только владелец")
    before = {"role": target.role}
    target.role = role
    await audit.record(
        session,
        action="organization.member_role",
        entity_type="organization",
        entity_id=org_id,
        actor_id=actor_id,
        before={**before, "user_id": str(target_user_id)},
        after={"role": role, "user_id": str(target_user_id)},
    )


async def remove_member(
    session: AsyncSession, org_id: uuid.UUID, actor_id: uuid.UUID, target_user_id: uuid.UUID
) -> None:
    actor = await get_membership(session, org_id, actor_id)
    target = await get_membership(session, org_id, target_user_id)
    if actor_id == target_user_id:
        if actor.role == OrgRole.OWNER:
            raise Conflict("Владелец не может покинуть организацию. Передайте права или удалите её.")
    else:
        _check_can_manage(actor, target)
    await session.delete(target)
    await audit.record(
        session,
        action="organization.member_remove",
        entity_type="organization",
        entity_id=org_id,
        actor_id=actor_id,
        before={"user_id": str(target_user_id)},
    )


async def transfer_ownership(
    session: AsyncSession, org_id: uuid.UUID, actor_id: uuid.UUID, new_owner_id: uuid.UUID
) -> None:
    actor = await get_membership(session, org_id, actor_id)
    require_role(actor, OrgRole.OWNER)
    if new_owner_id == actor_id:
        raise Conflict("Вы уже владелец")
    target = await get_membership(session, org_id, new_owner_id)
    org = await session.get(Organization, org_id)
    assert org is not None
    new_owner_plan = await subscriptions.get_entitlements(session, new_owner_id)
    if not new_owner_plan.has(subscriptions.FEATURE_TEAMS):
        raise subscriptions.PlanRequired("Передать команду можно только участнику с тарифом «Бизнес»")
    target.role = OrgRole.OWNER
    actor.role = OrgRole.ADMIN
    org.owner_id = new_owner_id
    await audit.record(
        session,
        action="organization.transfer_ownership",
        entity_type="organization",
        entity_id=org_id,
        actor_id=actor_id,
        after={"owner_id": str(new_owner_id)},
    )


async def create_invite(
    session: AsyncSession, org_id: uuid.UUID, actor_id: uuid.UUID, data: InviteIn
) -> OrganizationInvite:
    actor = await get_membership(session, org_id, actor_id)
    require_role(actor, OrgRole.ADMIN)
    if actor.role != OrgRole.OWNER and data.role == OrgRole.ADMIN.value:
        raise Forbidden("Приглашать администраторов может только владелец")
    already_member = await session.scalar(
        select(OrganizationMember.id)
        .join(User, User.id == OrganizationMember.user_id)
        .where(OrganizationMember.organization_id == org_id, User.email == data.email)
    )
    if already_member is not None:
        raise Conflict("Пользователь уже состоит в организации")
    org = await session.get(Organization, org_id)
    assert org is not None
    ent = await _require_team_plan(session, org)
    seats = ent.limit(subscriptions.LIMIT_SEATS, 1)
    # A re-invite replaces the pending invite for the same email, so don't count that one twice.
    same_email_pending = await session.scalar(
        select(func.count())
        .select_from(OrganizationInvite)
        .where(
            OrganizationInvite.organization_id == org_id,
            OrganizationInvite.email == data.email,
            OrganizationInvite.accepted_at.is_(None),
            OrganizationInvite.revoked_at.is_(None),
            OrganizationInvite.expires_at > _now(),
        )
    )
    if await _seats_used(session, org_id, include_pending=True) - int(same_email_pending or 0) >= seats:
        raise subscriptions.LimitReached(
            f"На тарифе «{ent.plan.name}» в команде может быть до {seats} человек, включая владельца "
            "и отправленные приглашения"
        )
    # Re-inviting replaces the previous pending invitation.
    pending = await session.scalars(
        select(OrganizationInvite).where(
            OrganizationInvite.organization_id == org_id,
            OrganizationInvite.email == data.email,
            OrganizationInvite.accepted_at.is_(None),
            OrganizationInvite.revoked_at.is_(None),
        )
    )
    for old in pending:
        old.revoked_at = _now()
    token = new_opaque_token()
    invite = OrganizationInvite(
        organization_id=org_id,
        email=data.email,
        role=data.role,
        token_hash=hash_token(token),
        invited_by=actor_id,
        expires_at=_now() + timedelta(days=get_settings().invite_ttl_days),
    )
    session.add(invite)
    await session.flush()
    notifications.send_invite_email(data.email, org.name, token)
    await audit.record(
        session,
        action="organization.invite",
        entity_type="organization",
        entity_id=org_id,
        actor_id=actor_id,
        after={"email": data.email, "role": data.role},
    )
    return invite


async def list_invites(session: AsyncSession, org_id: uuid.UUID, actor_id: uuid.UUID) -> list[OrganizationInvite]:
    actor = await get_membership(session, org_id, actor_id)
    require_role(actor, OrgRole.ADMIN)
    result = await session.scalars(
        select(OrganizationInvite)
        .where(
            OrganizationInvite.organization_id == org_id,
            OrganizationInvite.accepted_at.is_(None),
            OrganizationInvite.revoked_at.is_(None),
            OrganizationInvite.expires_at > _now(),
        )
        .order_by(OrganizationInvite.created_at.desc())
    )
    return list(result)


async def revoke_invite(session: AsyncSession, org_id: uuid.UUID, actor_id: uuid.UUID, invite_id: uuid.UUID) -> None:
    actor = await get_membership(session, org_id, actor_id)
    require_role(actor, OrgRole.ADMIN)
    invite = await session.get(OrganizationInvite, invite_id)
    if invite is None or invite.organization_id != org_id or invite.revoked_at or invite.accepted_at:
        raise NotFound("Приглашение не найдено")
    invite.revoked_at = _now()


async def accept_invite(session: AsyncSession, user: User, token: str) -> OrganizationOut:
    invite = await session.scalar(
        select(OrganizationInvite).where(OrganizationInvite.token_hash == hash_token(token)).with_for_update()
    )
    if invite is None or invite.accepted_at is not None or invite.revoked_at is not None or invite.expires_at < _now():
        raise InvalidInvite()
    if invite.email.lower() != user.email.lower():
        raise Forbidden("Приглашение отправлено на другой email")
    org = await session.get(Organization, invite.organization_id)
    if org is None:
        raise InvalidInvite()
    existing = await session.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org.id, OrganizationMember.user_id == user.id
        )
    )
    if existing is None:
        ent = await _require_team_plan(session, org)
        if await _seats_used(session, org.id, include_pending=False) >= ent.limit(subscriptions.LIMIT_SEATS, 1):
            raise subscriptions.LimitReached("В команде не осталось свободных мест")
        existing = OrganizationMember(
            organization_id=org.id,
            user_id=user.id,
            role=invite.role,
            invited_at=invite.created_at,
            joined_at=_now(),
        )
        session.add(existing)
        await audit.record(
            session,
            action="organization.member_join",
            entity_type="organization",
            entity_id=org.id,
            actor_id=user.id,
            after={"role": invite.role},
        )
    invite.accepted_at = _now()
    return await _out(session, org, existing.role)


async def memberships_for_export(session: AsyncSession, user_id: uuid.UUID) -> list[dict[str, Any]]:
    return [
        {"organization_id": str(o.id), "name": o.name, "role": o.my_role} for o in await list_for_user(session, user_id)
    ]


async def handle_user_deletion(session: AsyncSession, user_id: uuid.UUID) -> None:
    owned = list(await session.scalars(select(Organization).where(Organization.owner_id == user_id)))
    for org in owned:
        others = await session.scalar(
            select(func.count())
            .select_from(OrganizationMember)
            .where(OrganizationMember.organization_id == org.id, OrganizationMember.user_id != user_id)
        )
        if others:
            raise Conflict(f"Сначала передайте права на организацию «{org.name}» другому участнику или удалите её")
    for org in owned:
        await session.delete(org)
    await session.execute(delete(OrganizationMember).where(OrganizationMember.user_id == user_id))
