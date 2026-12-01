"""Password hashing (Argon2id), JWT access tokens, opaque tokens, HMAC for PII."""

import hashlib
import hmac
import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings

_hasher = PasswordHasher()  # argon2id with library defaults (RFC 9106 low-memory profile)
JWT_ALG = "HS256"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def create_access_token(user_id: uuid.UUID, session_id: uuid.UUID) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "sid": str(session_id),
        "typ": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_ttl_min),
    }
    return jwt.encode(payload, settings.secret_key.get_secret_value(), algorithm=JWT_ALG)


def decode_access_token(token: str) -> dict[str, Any] | None:
    try:
        payload: dict[str, Any] = jwt.decode(token, get_settings().secret_key.get_secret_value(), algorithms=[JWT_ALG])
    except jwt.PyJWTError:
        return None
    return payload if payload.get("typ") == "access" else None


def new_opaque_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Tokens are stored hashed so a DB leak doesn't expose live sessions/links."""
    return hashlib.sha256(token.encode()).hexdigest()


def pii_hmac(value: str) -> str:
    """Keyed hash for identifiers we must match but not store in clear (IP, phone, VIN)."""
    key = get_settings().pii_hmac_pepper.get_secret_value().encode()
    return hmac.new(key, value.encode(), hashlib.sha256).hexdigest()


PASSWORD_MIN = 8


def validate_password_strength(value: str) -> str:
    if len(value) < PASSWORD_MIN:
        raise ValueError(f"Пароль должен быть не короче {PASSWORD_MIN} символов")
    if not re.search(r"[A-Za-zА-Яа-яЁё]", value) or not re.search(r"\d", value):
        raise ValueError("Пароль должен содержать буквы и цифры")
    return value
