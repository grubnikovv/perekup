import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.security import validate_password_strength


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)
    full_name: str | None = Field(default=None, max_length=200)
    accept_terms: Literal[True] = Field(description="Согласие с пользовательским соглашением")
    accept_pdn: Literal[True] = Field(description="Согласие на обработку персональных данных (152-ФЗ)")
    accept_marketing: bool = False

    _pw = field_validator("password")(validate_password_strength)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class EmailIn(BaseModel):
    email: EmailStr


class PasswordResetIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: str = Field(max_length=128)

    _pw = field_validator("password")(validate_password_strength)


class SessionOut(BaseModel):
    id: uuid.UUID
    user_agent: str | None
    created_at: datetime
    last_used_at: datetime | None
    expires_at: datetime
    current: bool


class MessageOut(BaseModel):
    detail: str
