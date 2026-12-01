import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request

from app.core.deps import DbSession
from app.core.errors import Forbidden, Unauthorized
from app.core.security import decode_access_token
from app.modules.auth import service
from app.modules.users.public import User, UserRole, UserStatus

ACCESS_COOKIE = "access_token"


@dataclass(frozen=True)
class AuthContext:
    user: User
    session_id: uuid.UUID


def _extract_token(request: Request) -> str | None:
    if token := request.cookies.get(ACCESS_COOKIE):
        return token
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:]
    return None


async def get_auth_context(request: Request, session: DbSession) -> AuthContext:
    token = _extract_token(request)
    payload = decode_access_token(token) if token else None
    if payload is None:
        raise Unauthorized()
    try:
        user_id, session_id = uuid.UUID(payload["sub"]), uuid.UUID(payload["sid"])
    except (KeyError, ValueError) as exc:
        raise Unauthorized() from exc
    user = await session.get(User, user_id)
    if user is None or user.status != UserStatus.ACTIVE:
        raise Unauthorized()
    if not await service.is_session_active(session, session_id):
        raise Unauthorized("Сессия завершена, войдите снова")
    return AuthContext(user=user, session_id=session_id)


async def get_current_user(ctx: Annotated[AuthContext, Depends(get_auth_context)]) -> User:
    return ctx.user


async def require_admin(user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role != UserRole.ADMIN:
        raise Forbidden()
    return user


CurrentAuth = Annotated[AuthContext, Depends(get_auth_context)]
CurrentUser = Annotated[User, Depends(get_current_user)]
AdminUser = Annotated[User, Depends(require_admin)]
