from typing import Any

from fastapi import APIRouter, Response, status

from app.core.deps import DbSession
from app.core.security import verify_password
from app.modules.audit_logs import public as audit
from app.modules.auth.public import CurrentUser, revoke_all_sessions
from app.modules.organizations import public as organizations
from app.modules.subscriptions import public as subscriptions
from app.modules.users import service
from app.modules.users.schemas import (
    ConsentIn,
    ConsentOut,
    DeleteAccountIn,
    PasswordChangeIn,
    SettingsUpdateIn,
    UserOut,
    UserUpdateIn,
)

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me")
async def get_me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


@router.patch("/me")
async def update_me(data: UserUpdateIn, user: CurrentUser, session: DbSession) -> UserOut:
    return UserOut.model_validate(await service.update_profile(session, user, data))


@router.patch("/me/settings")
async def update_settings(data: SettingsUpdateIn, user: CurrentUser) -> UserOut:
    return UserOut.model_validate(await service.update_settings(user, data))


@router.post("/me/password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(data: PasswordChangeIn, user: CurrentUser, session: DbSession) -> None:
    await service.change_password(session, user, data.current_password, data.new_password)


@router.get("/me/consents")
async def list_consents(user: CurrentUser, session: DbSession) -> list[ConsentOut]:
    return [ConsentOut.model_validate(c) for c in await service.list_consents(session, user.id)]


@router.post("/me/consents", status_code=status.HTTP_204_NO_CONTENT)
async def add_consent(data: ConsentIn, user: CurrentUser, session: DbSession) -> None:
    await service.add_consent(session, user, data)


@router.post("/me/export")
async def export_data(user: CurrentUser, session: DbSession) -> dict[str, Any]:
    """Export of the user's personal data (152-ФЗ). Synchronous while the data set is small."""
    memberships = await organizations.memberships_for_export(session, user.id)
    return await service.export_personal_data(session, user, {"organizations": memberships})


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_me(data: DeleteAccountIn, user: CurrentUser, session: DbSession, response: Response) -> None:
    if not verify_password(user.password_hash, data.password):
        raise service.WrongPassword("Неверный пароль")
    await organizations.handle_user_deletion(session, user.id)
    await revoke_all_sessions(session, user.id, "account_deleted")
    await subscriptions.cancel_all(session, user.id)
    await audit.record(session, action="user.deleted", entity_type="user", entity_id=user.id, actor_id=user.id)
    service.anonymize(user)
    for name, path in (("access_token", "/"), ("refresh_token", "/api/v1/auth"), ("csrf_token", "/")):
        response.delete_cookie(name, path=path)
