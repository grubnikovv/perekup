import uuid

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.deps import DbSession
from app.core.errors import NotFound, Unauthorized
from app.core.rate_limit import client_ip, limit_by_ip
from app.core.security import pii_hmac
from app.modules.auth import service
from app.modules.auth.cookies import REFRESH_COOKIE, clear_auth_cookies, set_auth_cookies
from app.modules.auth.deps import CurrentAuth
from app.modules.auth.models import UserSession
from app.modules.auth.schemas import (
    EmailIn,
    LoginIn,
    MessageOut,
    PasswordResetIn,
    RegisterIn,
    SessionOut,
    TokenIn,
)
from app.modules.users.public import UserOut

router = APIRouter(prefix="/auth", tags=["auth"])

login_limit = Depends(limit_by_ip("login", lambda s: s.rate_limit_login_per_min))
register_limit = Depends(limit_by_ip("register", lambda s: s.rate_limit_register_per_min))
password_limit = Depends(limit_by_ip("password", lambda s: s.rate_limit_password_per_min))


def _ip_hash(request: Request) -> str:
    return pii_hmac(client_ip(request))


@router.post("/register", status_code=status.HTTP_201_CREATED, dependencies=[register_limit])
async def register(data: RegisterIn, request: Request, session: DbSession) -> UserOut:
    user = await service.register(session, data, _ip_hash(request))
    return UserOut.model_validate(user)


@router.post("/verify-email", dependencies=[password_limit])
async def verify_email(data: TokenIn, session: DbSession) -> UserOut:
    return UserOut.model_validate(await service.verify_email(session, data.token))


@router.post("/resend-verification", status_code=status.HTTP_202_ACCEPTED, dependencies=[password_limit])
async def resend_verification(data: EmailIn, session: DbSession) -> MessageOut:
    await service.resend_verification(session, data.email)
    return MessageOut(detail="Если email ожидает подтверждения, мы отправили новое письмо")


@router.post("/login", dependencies=[login_limit])
async def login(data: LoginIn, request: Request, response: Response, session: DbSession) -> UserOut:
    issued = await service.login(
        session, data.email, data.password, request.headers.get("user-agent"), _ip_hash(request)
    )
    set_auth_cookies(response, issued.access_token, issued.refresh_token)
    return UserOut.model_validate(issued.user)


@router.post("/refresh")
async def refresh(request: Request, response: Response, session: DbSession) -> UserOut:
    token = request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise Unauthorized("Сессия истекла, войдите снова")
    try:
        issued = await service.refresh(session, token, request.headers.get("user-agent"), _ip_hash(request))
    except Unauthorized:
        clear_auth_cookies(response)
        raise
    set_auth_cookies(response, issued.access_token, issued.refresh_token)
    return UserOut.model_validate(issued.user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request, response: Response, session: DbSession) -> None:
    await service.logout(session, request.cookies.get(REFRESH_COOKIE))
    clear_auth_cookies(response)


@router.post("/password/forgot", status_code=status.HTTP_202_ACCEPTED, dependencies=[password_limit])
async def forgot_password(data: EmailIn, session: DbSession) -> MessageOut:
    await service.forgot_password(session, data.email)
    return MessageOut(detail="Если такой email зарегистрирован, мы отправили ссылку для сброса пароля")


@router.post("/password/reset", dependencies=[password_limit])
async def reset_password(data: PasswordResetIn, request: Request, session: DbSession) -> MessageOut:
    await service.reset_password(session, data.token, data.password, _ip_hash(request))
    return MessageOut(detail="Пароль изменён. Войдите с новым паролем.")


@router.get("/sessions")
async def list_sessions(auth: CurrentAuth, session: DbSession) -> list[SessionOut]:
    current = await session.get(UserSession, auth.session_id)
    current_family = current.family_id if current else None
    return [
        SessionOut(
            id=s.id,
            user_agent=s.user_agent,
            created_at=s.created_at,
            last_used_at=s.last_used_at,
            expires_at=s.expires_at,
            current=s.family_id == current_family,
        )
        for s in await service.list_sessions(session, auth.user.id)
    ]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_session(session_id: uuid.UUID, auth: CurrentAuth, session: DbSession) -> None:
    if not await service.revoke_session(session, auth.user.id, session_id):
        raise NotFound("Сессия не найдена")
