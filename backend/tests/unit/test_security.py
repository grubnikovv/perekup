import uuid

import jwt
import pytest

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    hash_token,
    pii_hmac,
    validate_password_strength,
    verify_password,
)


def test_password_hash_is_argon2id_and_verifies() -> None:
    h = hash_password("Secret-pass-123")
    assert h.startswith("$argon2id$")
    assert verify_password(h, "Secret-pass-123")
    assert not verify_password(h, "wrong")
    assert not verify_password("not-a-hash", "whatever")


def test_access_token_roundtrip_and_tamper() -> None:
    uid, sid = uuid.uuid4(), uuid.uuid4()
    token = create_access_token(uid, sid)
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == str(uid)
    assert payload["sid"] == str(sid)
    assert decode_access_token(token[:-2] + "xx") is None
    forged = jwt.encode(
        {"sub": str(uid), "sid": str(sid), "typ": "access"},
        "other-key-that-is-long-enough-for-hs256-0000",
        algorithm="HS256",
    )
    assert decode_access_token(forged) is None
    refresh_like = jwt.encode(
        {"sub": str(uid), "typ": "refresh"}, get_settings().secret_key.get_secret_value(), algorithm="HS256"
    )
    assert decode_access_token(refresh_like) is None


def test_token_and_pii_hashes_are_deterministic_and_opaque() -> None:
    assert hash_token("abc") == hash_token("abc") != "abc"
    assert pii_hmac("127.0.0.1") == pii_hmac("127.0.0.1")
    assert pii_hmac("127.0.0.1") != hash_token("127.0.0.1")


@pytest.mark.parametrize("weak", ["short1", "onlyletters", "1234567890"])
def test_password_policy_rejects_weak(weak: str) -> None:
    with pytest.raises(ValueError, match="Пароль"):
        validate_password_strength(weak)


def test_password_policy_accepts_cyrillic() -> None:
    assert validate_password_strength("Пароль2026")
