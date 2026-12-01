import secrets
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.security import hash_password, new_opaque_token, verify_password
from app.modules.audit_logs import public as audit
from app.modules.users.models import CONSENT_DOCUMENT_VERSION, ConsentType, User, UserConsent, UserStatus
from app.modules.users.schemas import ConsentIn, SettingsUpdateIn, UserSettings, UserUpdateIn

PUBLIC_ID_MIN, PUBLIC_ID_MAX = 1_000_000, 9_999_999


async def allocate_public_id(session: AsyncSession) -> int:
    """Random 7-digit number, unique among users (random so it doesn't reveal the user count)."""
    for _ in range(20):
        candidate = PUBLIC_ID_MIN + secrets.randbelow(PUBLIC_ID_MAX - PUBLIC_ID_MIN + 1)
        if await session.scalar(select(User.id).where(User.public_id == candidate)) is None:
            return candidate
    raise RuntimeError("could not allocate a public id")


async def find_user(session: AsyncSession, query: str) -> User | None:
    """Find a user by public ID ("4829137" or "ID 4829137") or by email."""
    q = query.strip()
    digits = q.upper().removeprefix("ID").strip()
    stmt = (
        select(User).where(User.public_id == int(digits)) if digits.isdigit() else select(User).where(User.email == q)
    )
    user: User | None = await session.scalar(stmt)
    return user


class WrongPassword(AppError):
    status, code, title = 400, "wrong_password", "Неверный текущий пароль"


async def update_profile(session: AsyncSession, user: User, data: UserUpdateIn) -> User:
    changes = data.model_dump(exclude_unset=True)
    if "full_name" in changes:
        user.full_name = changes["full_name"]
    if changes.get("allow_ml_training") is not None:
        user.allow_ml_training = changes["allow_ml_training"]
        session.add(
            UserConsent(
                user_id=user.id,
                consent_type=ConsentType.ML_TRAINING,
                document_version=CONSENT_DOCUMENT_VERSION,
                granted=user.allow_ml_training,
            )
        )
    return user


async def update_settings(user: User, data: SettingsUpdateIn) -> User:
    merged = UserSettings.model_validate(user.settings or {}).model_dump()
    merged.update(data.model_dump(exclude_unset=True, exclude_none=True))
    user.settings = UserSettings.model_validate(merged).model_dump()
    return user


async def change_password(session: AsyncSession, user: User, current: str, new: str) -> None:
    if not verify_password(user.password_hash, current):
        raise WrongPassword()
    user.password_hash = hash_password(new)
    await audit.record(session, action="user.password_changed", entity_type="user", entity_id=user.id, actor_id=user.id)


async def list_consents(session: AsyncSession, user_id: uuid.UUID) -> list[UserConsent]:
    result = await session.scalars(
        select(UserConsent).where(UserConsent.user_id == user_id).order_by(UserConsent.created_at)
    )
    return list(result)


async def add_consent(session: AsyncSession, user: User, data: ConsentIn) -> None:
    session.add(
        UserConsent(
            user_id=user.id,
            consent_type=data.consent_type,
            document_version=CONSENT_DOCUMENT_VERSION,
            granted=data.granted,
        )
    )
    if data.consent_type == ConsentType.ML_TRAINING.value:
        user.allow_ml_training = data.granted


async def export_personal_data(session: AsyncSession, user: User, extra: dict[str, Any]) -> dict[str, Any]:
    consents = await list_consents(session, user.id)
    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "user": {
            "id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "status": user.status,
            "created_at": user.created_at.isoformat(),
            "email_verified_at": user.email_verified_at.isoformat() if user.email_verified_at else None,
            "telegram_linked": user.telegram_chat_id is not None,
            "allow_ml_training": user.allow_ml_training,
            "settings": user.settings,
        },
        "consents": [
            {
                "type": c.consent_type,
                "granted": c.granted,
                "document_version": c.document_version,
                "at": c.created_at.isoformat(),
            }
            for c in consents
        ],
        **extra,
    }


def anonymize(user: User) -> None:
    """152-ФЗ: remove personal data but keep the row so foreign keys and audit stay consistent."""
    user.email = f"deleted-{user.id}@deleted.invalid"
    user.full_name = None
    user.password_hash = hash_password(new_opaque_token())
    user.telegram_chat_id = None
    user.settings = {}
    user.allow_ml_training = False
    user.status = UserStatus.DELETED
    user.deleted_at = datetime.now(UTC)
