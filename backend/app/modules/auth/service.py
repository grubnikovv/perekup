"""Registration, login, refresh-token rotation, email verification and password reset."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError, Conflict, Forbidden, Unauthorized
from app.core.security import (
    create_access_token,
    hash_password,
    hash_token,
    new_opaque_token,
    password_needs_rehash,
    verify_password,
)
from app.modules.audit_logs import public as audit
from app.modules.auth.models import AuthToken, TokenPurpose, UserSession
from app.modules.auth.schemas import RegisterIn
from app.modules.notifications import public as notifications
from app.modules.users.public import (
    CONSENT_DOCUMENT_VERSION,
    ConsentType,
    User,
    UserConsent,
    UserStatus,
    allocate_public_id,
)

# Concurrent refreshes from several browser tabs present the same token twice within a few seconds.
# Inside this window a replayed token is treated as a race, not as theft.
REFRESH_REUSE_GRACE = timedelta(seconds=20)

_DUMMY_HASH = hash_password("timing-equalizer-password-1")


class EmailNotVerified(AppError):
    status, code, title = 403, "email_not_verified", "Email не подтверждён"


class InvalidToken(AppError):
    status, code, title = 400, "invalid_token", "Ссылка недействительна или устарела"


@dataclass
class IssuedSession:
    user: User
    session_id: uuid.UUID
    access_token: str
    refresh_token: str


def _now() -> datetime:
    return datetime.now(UTC)


async def get_user_by_email(session: AsyncSession, email: str) -> User | None:
    user: User | None = await session.scalar(select(User).where(User.email == email.strip()))
    return user


async def _issue_token(session: AsyncSession, user_id: uuid.UUID, purpose: TokenPurpose, ttl: timedelta) -> str:
    token = new_opaque_token()
    session.add(AuthToken(user_id=user_id, purpose=purpose, token_hash=hash_token(token), expires_at=_now() + ttl))
    return token


async def _consume_token(session: AsyncSession, token: str, purpose: TokenPurpose) -> AuthToken:
    record = await session.scalar(
        select(AuthToken).where(AuthToken.token_hash == hash_token(token), AuthToken.purpose == purpose)
    )
    if record is None or record.used_at is not None or record.expires_at < _now():
        raise InvalidToken()
    record.used_at = _now()
    return record


async def register(session: AsyncSession, data: RegisterIn, ip_hash: str | None) -> User:
    settings = get_settings()
    if await get_user_by_email(session, data.email) is not None:
        raise Conflict("Пользователь с таким email уже зарегистрирован")
    require_verification = settings.auth_require_email_verification
    user = User(
        email=data.email.strip(),
        public_id=await allocate_public_id(session),
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        status=UserStatus.PENDING_VERIFICATION if require_verification else UserStatus.ACTIVE,
        email_verified_at=None if require_verification else _now(),
        settings={},
    )
    session.add(user)
    await session.flush()
    for consent_type, granted in (
        (ConsentType.TERMS, True),
        (ConsentType.PDN_PROCESSING, True),
        (ConsentType.MARKETING, data.accept_marketing),
    ):
        session.add(
            UserConsent(
                user_id=user.id,
                consent_type=consent_type,
                document_version=CONSENT_DOCUMENT_VERSION,
                granted=granted,
                ip_hash=ip_hash,
            )
        )
    await audit.record(
        session, action="user.register", entity_type="user", entity_id=user.id, actor_id=user.id, ip_hash=ip_hash
    )
    if require_verification:
        token = await _issue_token(
            session, user.id, TokenPurpose.EMAIL_VERIFY, timedelta(hours=settings.email_token_ttl_hours)
        )
        notifications.send_verification_email(user.email, token)
    return user


async def _create_session(
    session: AsyncSession, user: User, family_id: uuid.UUID, user_agent: str | None, ip_hash: str | None
) -> IssuedSession:
    refresh = new_opaque_token()
    record = UserSession(
        user_id=user.id,
        token_hash=hash_token(refresh),
        family_id=family_id,
        user_agent=(user_agent or "")[:300] or None,
        ip_hash=ip_hash,
        expires_at=_now() + timedelta(days=get_settings().refresh_token_ttl_days),
        last_used_at=_now(),
    )
    session.add(record)
    await session.flush()
    return IssuedSession(
        user=user,
        session_id=record.id,
        access_token=create_access_token(user.id, record.id),
        refresh_token=refresh,
    )


def ensure_can_sign_in(user: User) -> None:
    if user.status == UserStatus.BLOCKED:
        raise Forbidden("Учётная запись заблокирована. Обратитесь в поддержку.")
    if user.status == UserStatus.DELETED:
        raise Unauthorized("Неверный email или пароль")
    if user.status == UserStatus.PENDING_VERIFICATION and get_settings().auth_require_email_verification:
        raise EmailNotVerified("Подтвердите email по ссылке из письма")


async def login(
    session: AsyncSession, email: str, password: str, user_agent: str | None, ip_hash: str | None
) -> IssuedSession:
    user = await get_user_by_email(session, email)
    if user is None:
        verify_password(_DUMMY_HASH, password)  # equalize timing for unknown emails
        raise Unauthorized("Неверный email или пароль")
    if not verify_password(user.password_hash, password):
        raise Unauthorized("Неверный email или пароль")
    ensure_can_sign_in(user)
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    await audit.record(
        session, action="auth.login", entity_type="user", entity_id=user.id, actor_id=user.id, ip_hash=ip_hash
    )
    return await _create_session(session, user, uuid.uuid4(), user_agent, ip_hash)


async def revoke_family(session: AsyncSession, family_id: uuid.UUID, reason: str) -> None:
    await session.execute(
        update(UserSession)
        .where(UserSession.family_id == family_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=_now(), revoke_reason=reason)
    )


async def refresh(
    session: AsyncSession, refresh_token: str, user_agent: str | None, ip_hash: str | None
) -> IssuedSession:
    record = await session.scalar(
        select(UserSession).where(UserSession.token_hash == hash_token(refresh_token)).with_for_update()
    )
    if record is None or record.expires_at < _now():
        raise Unauthorized("Сессия истекла, войдите снова")
    if record.revoked_at is not None:
        rotated_recently = record.revoke_reason == "rotated" and _now() - record.revoked_at < REFRESH_REUSE_GRACE
        if not rotated_recently:
            # A rotated token was presented again: assume theft and kill the whole session family.
            await revoke_family(session, record.family_id, "reuse_detected")
            await audit.record(
                session,
                action="auth.refresh_reuse_detected",
                entity_type="user",
                entity_id=record.user_id,
                actor_id=record.user_id,
                ip_hash=ip_hash,
            )
            # Commit the revocation even though the request fails.
            await session.commit()
            raise Unauthorized("Сессия недействительна, войдите снова")
    user = await session.get(User, record.user_id)
    if user is None:
        raise Unauthorized("Сессия недействительна, войдите снова")
    ensure_can_sign_in(user)
    if record.revoked_at is None:
        record.revoked_at = _now()
        record.revoke_reason = "rotated"
    return await _create_session(session, user, record.family_id, user_agent, ip_hash)


async def logout(session: AsyncSession, refresh_token: str | None) -> None:
    if not refresh_token:
        return
    record = await session.scalar(select(UserSession).where(UserSession.token_hash == hash_token(refresh_token)))
    if record is not None:
        await revoke_family(session, record.family_id, "logout")


async def revoke_all_sessions(session: AsyncSession, user_id: uuid.UUID, reason: str) -> None:
    await session.execute(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=_now(), revoke_reason=reason)
    )


async def is_session_active(session: AsyncSession, session_id: uuid.UUID) -> bool:
    record = await session.get(UserSession, session_id)
    if record is None:
        return False
    # A session that was merely rotated stays valid until its access token expires.
    return record.revoked_at is None or record.revoke_reason == "rotated"


async def verify_email(session: AsyncSession, token: str) -> User:
    record = await _consume_token(session, token, TokenPurpose.EMAIL_VERIFY)
    user = await session.get(User, record.user_id)
    if user is None:
        raise InvalidToken()
    if user.status == UserStatus.PENDING_VERIFICATION:
        user.status = UserStatus.ACTIVE
    user.email_verified_at = user.email_verified_at or _now()
    await audit.record(session, action="user.email_verified", entity_type="user", entity_id=user.id, actor_id=user.id)
    return user


async def resend_verification(session: AsyncSession, email: str) -> None:
    user = await get_user_by_email(session, email)
    if user is None or user.status != UserStatus.PENDING_VERIFICATION:
        return
    token = await _issue_token(
        session, user.id, TokenPurpose.EMAIL_VERIFY, timedelta(hours=get_settings().email_token_ttl_hours)
    )
    notifications.send_verification_email(user.email, token)


async def forgot_password(session: AsyncSession, email: str) -> None:
    user = await get_user_by_email(session, email)
    if user is None or user.status not in (UserStatus.ACTIVE, UserStatus.PENDING_VERIFICATION):
        return
    token = await _issue_token(
        session, user.id, TokenPurpose.PASSWORD_RESET, timedelta(minutes=get_settings().password_reset_ttl_min)
    )
    notifications.send_password_reset_email(user.email, token)


async def reset_password(session: AsyncSession, token: str, password: str, ip_hash: str | None) -> None:
    record = await _consume_token(session, token, TokenPurpose.PASSWORD_RESET)
    user = await session.get(User, record.user_id)
    if user is None or user.status in (UserStatus.BLOCKED, UserStatus.DELETED):
        raise InvalidToken()
    user.password_hash = hash_password(password)
    if user.status == UserStatus.PENDING_VERIFICATION:  # the link proves email ownership
        user.status = UserStatus.ACTIVE
        user.email_verified_at = _now()
    await revoke_all_sessions(session, user.id, "password_reset")
    await audit.record(
        session, action="auth.password_reset", entity_type="user", entity_id=user.id, actor_id=user.id, ip_hash=ip_hash
    )


async def list_sessions(session: AsyncSession, user_id: uuid.UUID) -> list[UserSession]:
    result = await session.scalars(
        select(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None), UserSession.expires_at > _now())
        .order_by(UserSession.created_at.desc())
    )
    return list(result)


async def revoke_session(session: AsyncSession, user_id: uuid.UUID, session_id: uuid.UUID) -> bool:
    record = await session.get(UserSession, session_id)
    if record is None or record.user_id != user_id:
        return False
    await revoke_family(session, record.family_id, "user_revoked")
    return True
