import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.enums import check_in
from app.shared.models import Base, Timestamps, UUIDPk


class SourceType(StrEnum):
    CLASSIFIED_FEED = "classified_feed"
    AUCTION = "auction"
    LEASING_STOCK = "leasing_stock"
    BANK_STOCK = "bank_stock"
    INSURANCE = "insurance"
    GOV_REGISTRY = "gov_registry"
    IMPORT = "import"
    MANUAL = "manual"
    DEMO = "demo"


class SourceStatus(StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"
    ERROR = "error"
    NOT_CONFIGURED = "not_configured"


class SyncStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    PARTIALLY_FAILED = "partially_failed"
    FAILED = "failed"


class Source(UUIDPk, Timestamps, Base):
    __tablename__ = "sources"
    __table_args__ = (
        CheckConstraint(check_in("source_type", SourceType), name="source_type"),
        CheckConstraint(check_in("status", SourceStatus), name="status"),
    )

    name: Mapped[str] = mapped_column(String(150))
    adapter_key: Mapped[str] = mapped_column(String(64), unique=True)
    source_type: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default=SourceStatus.NOT_CONFIGURED)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    # Platform sources feed the shared market; personal ones (import, manual) are private to their owner.
    is_platform: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    sync_interval_sec: Mapped[int | None] = mapped_column(Integer)
    configuration: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    rate_limit: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)


class SyncJob(UUIDPk, Timestamps, Base):
    __tablename__ = "sync_jobs"
    __table_args__ = (
        CheckConstraint(check_in("status", SyncStatus), name="status"),
        Index("ix_sync_jobs__source_started", "source_id", "started_at"),
    )

    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(20), default=SyncStatus.QUEUED)
    triggered_by: Mapped[str] = mapped_column(String(20), default="schedule")  # schedule | admin | upload
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    received_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    updated_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    unchanged_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    dropped_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    errors: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, server_default="[]")
