import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import CITEXT, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.enums import check_in
from app.shared.models import Base, CreatedAt, Timestamps, UUIDPk

CONSENT_DOCUMENT_VERSION = "2026-12-01"


class UserRole(StrEnum):
    USER = "user"
    ADMIN = "admin"
    SUPPORT = "support"


class UserStatus(StrEnum):
    PENDING_VERIFICATION = "pending_verification"
    ACTIVE = "active"
    BLOCKED = "blocked"
    DELETED = "deleted"


class ConsentType(StrEnum):
    PDN_PROCESSING = "pdn_processing"
    TERMS = "terms"
    MARKETING = "marketing"
    ML_TRAINING = "ml_training"


class User(UUIDPk, Timestamps, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(check_in("role", UserRole), name="role"),
        CheckConstraint(check_in("status", UserStatus), name="status"),
    )

    email: Mapped[str] = mapped_column(CITEXT, unique=True)
    # Short public number shown in the profile ("ID 4829137"): lets the owner find a user without the email.
    public_id: Mapped[int] = mapped_column(Integer, unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(16), default=UserRole.USER)
    status: Mapped[str] = mapped_column(String(32), default=UserStatus.PENDING_VERIFICATION)
    full_name: Mapped[str | None] = mapped_column(String(200))
    telegram_chat_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    allow_ml_training: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UserConsent(UUIDPk, CreatedAt, Base):
    """Append-only consent journal (152-ФЗ)."""

    __tablename__ = "user_consents"
    __table_args__ = (CheckConstraint(check_in("consent_type", ConsentType), name="consent_type"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    consent_type: Mapped[str] = mapped_column(String(32))
    document_version: Mapped[str] = mapped_column(String(32))
    granted: Mapped[bool] = mapped_column(Boolean)
    ip_hash: Mapped[str | None] = mapped_column(String(64))
