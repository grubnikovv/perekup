import re
import uuid
from datetime import datetime
from typing import Any, Literal, cast
from zoneinfo import available_timezones

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.security import validate_password_strength

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class QuietHours(BaseModel):
    enabled: bool = False
    start: str = "23:00"
    end: str = "08:00"

    @field_validator("start", "end")
    @classmethod
    def _hhmm(cls, v: str) -> str:
        if not _TIME_RE.match(v):
            raise ValueError("Время в формате ЧЧ:ММ")
        return v


def _validate_timezone(v: str | None) -> str | None:
    if v is not None and v not in available_timezones():
        raise ValueError("Неизвестный часовой пояс")
    return v


class UserSettings(BaseModel):
    theme: Literal["system", "light", "dark"] = "system"
    timezone: str = "Europe/Moscow"
    quiet_hours: QuietHours = Field(default_factory=QuietHours)

    _tz = field_validator("timezone")(_validate_timezone)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    public_id: int
    email: str
    full_name: str | None
    role: str
    status: str
    email_verified_at: datetime | None
    telegram_linked: bool = False
    allow_ml_training: bool
    settings: UserSettings
    created_at: datetime

    @model_validator(mode="before")
    @classmethod
    def _from_orm(cls, data: object) -> object:
        if hasattr(data, "telegram_chat_id"):
            obj = cast(Any, data)
            return {
                "id": obj.id,
                "public_id": obj.public_id,
                "email": obj.email,
                "full_name": obj.full_name,
                "role": obj.role,
                "status": obj.status,
                "email_verified_at": obj.email_verified_at,
                "telegram_linked": obj.telegram_chat_id is not None,
                "allow_ml_training": obj.allow_ml_training,
                "settings": UserSettings.model_validate(obj.settings or {}),
                "created_at": obj.created_at,
            }
        return data


class UserUpdateIn(BaseModel):
    full_name: str | None = Field(default=None, max_length=200)
    allow_ml_training: bool | None = None


class SettingsUpdateIn(BaseModel):
    theme: Literal["system", "light", "dark"] | None = None
    timezone: str | None = None
    quiet_hours: QuietHours | None = None

    _tz = field_validator("timezone")(_validate_timezone)


class PasswordChangeIn(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(max_length=128)

    @field_validator("new_password")
    @classmethod
    def _strength(cls, v: str) -> str:
        return validate_password_strength(v)


class DeleteAccountIn(BaseModel):
    password: str = Field(max_length=128)


class ConsentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    consent_type: str
    document_version: str
    granted: bool
    created_at: datetime


class ConsentIn(BaseModel):
    consent_type: Literal["marketing", "ml_training"]
    granted: bool
