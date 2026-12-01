import uuid

from fastapi import APIRouter, status

from app.core.deps import DbSession
from app.modules.auth.public import CurrentUser
from app.modules.organizations import service
from app.modules.organizations.models import OrganizationInvite
from app.modules.organizations.schemas import (
    AcceptInviteIn,
    InviteIn,
    InviteOut,
    MemberOut,
    MemberRoleIn,
    OrganizationIn,
    OrganizationOut,
    TransferOwnershipIn,
)

router = APIRouter(prefix="/organizations", tags=["organizations"])


def _invite_out(i: OrganizationInvite) -> InviteOut:
    return InviteOut(id=i.id, email=i.email, role=i.role, expires_at=i.expires_at, created_at=i.created_at)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_organization(data: OrganizationIn, user: CurrentUser, session: DbSession) -> OrganizationOut:
    return await service.create(session, user, data.name)


@router.get("")
async def list_organizations(user: CurrentUser, session: DbSession) -> list[OrganizationOut]:
    return await service.list_for_user(session, user.id)


@router.post("/invites/accept")
async def accept_invite(data: AcceptInviteIn, user: CurrentUser, session: DbSession) -> OrganizationOut:
    return await service.accept_invite(session, user, data.token)


@router.get("/{org_id}")
async def get_organization(org_id: uuid.UUID, user: CurrentUser, session: DbSession) -> OrganizationOut:
    return await service.get(session, org_id, user.id)


@router.patch("/{org_id}")
async def rename_organization(
    org_id: uuid.UUID, data: OrganizationIn, user: CurrentUser, session: DbSession
) -> OrganizationOut:
    return await service.rename(session, org_id, user.id, data.name)


@router.delete("/{org_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_organization(org_id: uuid.UUID, user: CurrentUser, session: DbSession) -> None:
    await service.delete_organization(session, org_id, user.id)


@router.get("/{org_id}/members")
async def list_members(org_id: uuid.UUID, user: CurrentUser, session: DbSession) -> list[MemberOut]:
    return await service.list_members(session, org_id, user.id)


@router.patch("/{org_id}/members/{member_user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def change_member_role(
    org_id: uuid.UUID, member_user_id: uuid.UUID, data: MemberRoleIn, user: CurrentUser, session: DbSession
) -> None:
    await service.change_role(session, org_id, user.id, member_user_id, data.role)


@router.delete("/{org_id}/members/{member_user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(org_id: uuid.UUID, member_user_id: uuid.UUID, user: CurrentUser, session: DbSession) -> None:
    await service.remove_member(session, org_id, user.id, member_user_id)


@router.post("/{org_id}/transfer-ownership", status_code=status.HTTP_204_NO_CONTENT)
async def transfer_ownership(
    org_id: uuid.UUID, data: TransferOwnershipIn, user: CurrentUser, session: DbSession
) -> None:
    await service.transfer_ownership(session, org_id, user.id, data.user_id)


@router.get("/{org_id}/invites")
async def list_invites(org_id: uuid.UUID, user: CurrentUser, session: DbSession) -> list[InviteOut]:
    return [_invite_out(i) for i in await service.list_invites(session, org_id, user.id)]


@router.post("/{org_id}/invites", status_code=status.HTTP_201_CREATED)
async def create_invite(org_id: uuid.UUID, data: InviteIn, user: CurrentUser, session: DbSession) -> InviteOut:
    return _invite_out(await service.create_invite(session, org_id, user.id, data))


@router.delete("/{org_id}/invites/{invite_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_invite(org_id: uuid.UUID, invite_id: uuid.UUID, user: CurrentUser, session: DbSession) -> None:
    await service.revoke_invite(session, org_id, user.id, invite_id)
