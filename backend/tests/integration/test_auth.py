from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.db import get_sessionmaker
from app.modules.audit_logs.models import AuditLog
from app.modules.auth import service as auth_service
from app.modules.notifications.email import outbox
from tests.conftest import PASSWORD, Client, last_token, make_client, register, signup

API = "/api/v1"


async def test_health_live(client: Client) -> None:
    r = await client.get(f"{API}/health/live")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_register_requires_consents_and_strong_password(client: Client) -> None:
    r = await client.post(f"{API}/auth/register", json={"email": "a@example.com", "password": PASSWORD})
    assert r.status_code == 400
    body = r.json()
    assert body["code"] == "validation_error"
    assert r.headers["content-type"].startswith("application/problem+json")
    r = await register(client, "a@example.com", password="short")
    assert r.status_code == 400


async def test_full_signup_flow_and_cookies(client: Client) -> None:
    r = await register(client, "Ivan@Example.com", full_name="Иван")
    assert r.status_code == 201
    assert r.json()["status"] == "pending_verification"
    assert len(outbox) == 1
    assert "verify-email" in outbox[0].text

    r = await client.post(f"{API}/auth/login", json={"email": "ivan@example.com", "password": PASSWORD})
    assert r.status_code == 403
    assert r.json()["code"] == "email_not_verified"

    r = await client.post(f"{API}/auth/verify-email", json={"token": last_token("verify-email")})
    assert r.status_code == 200
    assert r.json()["status"] == "active"

    # Email lookup is case-insensitive (citext).
    r = await client.post(f"{API}/auth/login", json={"email": "IVAN@example.com", "password": PASSWORD})
    assert r.status_code == 200
    set_cookie = r.headers.get_list("set-cookie")
    access = next(c for c in set_cookie if c.startswith("access_token="))
    refresh = next(c for c in set_cookie if c.startswith("refresh_token="))
    assert "HttpOnly" in access
    assert "SameSite=lax" in access
    assert "Path=/api/v1/auth" in refresh
    assert "HttpOnly" in refresh
    csrf = next(c for c in set_cookie if c.startswith("csrf_token="))
    assert "HttpOnly" not in csrf

    me = await client.get(f"{API}/users/me")
    assert me.status_code == 200
    assert me.json()["full_name"] == "Иван"


async def test_duplicate_email_conflict(client: Client) -> None:
    assert (await register(client, "dup@example.com")).status_code == 201
    r = await register(client, "DUP@example.com")
    assert r.status_code == 409
    assert r.json()["code"] == "conflict"


async def test_wrong_password_and_unknown_user_same_error(client: Client) -> None:
    await signup(client, "x@example.com")
    async with make_client(client._transport.app) as c:  # type: ignore[attr-defined]
        r1 = await c.post(f"{API}/auth/login", json={"email": "x@example.com", "password": "Wrong-pass-1"})
        r2 = await c.post(f"{API}/auth/login", json={"email": "nobody@example.com", "password": "Wrong-pass-1"})
    assert r1.status_code == r2.status_code == 401
    assert r1.json()["detail"] == r2.json()["detail"]


async def test_verification_token_is_single_use(client: Client) -> None:
    await register(client, "once@example.com")
    token = last_token("verify-email")
    assert (await client.post(f"{API}/auth/verify-email", json={"token": token})).status_code == 200
    r = await client.post(f"{API}/auth/verify-email", json={"token": token})
    assert r.status_code == 400
    assert r.json()["code"] == "invalid_token"


async def test_unauthenticated_access_is_rejected(client: Client) -> None:
    r = await client.get(f"{API}/users/me")
    assert r.status_code == 401
    assert r.json()["code"] == "unauthorized"


async def test_csrf_required_for_cookie_authenticated_mutations(client: Client) -> None:
    await signup(client, "csrf@example.com")
    raw = client.cookies.get("csrf_token")
    r = await client.patch(f"{API}/users/me", json={"full_name": "X"}, headers={"X-CSRF-Token": "forged"})
    assert r.status_code == 403
    assert r.json()["code"] == "csrf_failed"
    r = await client.patch(f"{API}/users/me", json={"full_name": "X"}, headers={"X-CSRF-Token": raw})
    assert r.status_code == 200


async def test_refresh_rotates_tokens(client: Client) -> None:
    await signup(client, "rot@example.com")
    old_refresh = client.cookies.get("refresh_token")
    r = await client.post(f"{API}/auth/refresh")
    assert r.status_code == 200
    assert client.cookies.get("refresh_token") != old_refresh
    assert (await client.get(f"{API}/users/me")).status_code == 200


async def test_refresh_token_reuse_revokes_family(client: Client, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_service, "REFRESH_REUSE_GRACE", timedelta(0))
    await signup(client, "reuse@example.com")
    stolen = client.cookies.get("refresh_token")
    assert (await client.post(f"{API}/auth/refresh")).status_code == 200
    legit = client.cookies.get("refresh_token")

    async with make_client(client._transport.app) as attacker:  # type: ignore[attr-defined]
        attacker.cookies.set("refresh_token", stolen, path="/api/v1/auth")
        attacker.cookies.set("csrf_token", "t")
        r = await attacker.post(f"{API}/auth/refresh", headers={"X-CSRF-Token": "t"})
        assert r.status_code == 401

    # The legitimate session from the same family is now dead too.
    client.cookies.set("refresh_token", legit, path="/api/v1/auth")
    assert (await client.post(f"{API}/auth/refresh")).status_code == 401
    async with get_sessionmaker()() as s:
        actions = list(await s.scalars(select(AuditLog.action)))
    assert "auth.refresh_reuse_detected" in actions


async def test_concurrent_refresh_within_grace_is_allowed(client: Client) -> None:
    await signup(client, "tabs@example.com")
    token = client.cookies.get("refresh_token")
    assert (await client.post(f"{API}/auth/refresh")).status_code == 200
    client.cookies.set("refresh_token", token, path="/api/v1/auth")
    assert (await client.post(f"{API}/auth/refresh")).status_code == 200


async def test_logout_invalidates_session(client: Client) -> None:
    await signup(client, "out@example.com")
    access = client.cookies.get("access_token")
    assert (await client.post(f"{API}/auth/logout")).status_code == 204
    # Even a still-unexpired access token stops working after logout.
    r = await client.get(f"{API}/users/me", headers={"Authorization": f"Bearer {access}"})
    assert r.status_code == 401


async def test_password_reset_flow_revokes_sessions(client: Client, other_client: Client) -> None:
    await signup(client, "reset@example.com")
    r = await other_client.post(f"{API}/auth/password/forgot", json={"email": "reset@example.com"})
    assert r.status_code == 202
    r = await other_client.post(f"{API}/auth/password/forgot", json={"email": "ghost@example.com"})
    assert r.status_code == 202  # no account enumeration
    token = last_token("reset-password")
    r = await other_client.post(f"{API}/auth/password/reset", json={"token": token, "password": "New-pass-456"})
    assert r.status_code == 200
    assert (await client.get(f"{API}/users/me")).status_code == 401
    bad = await other_client.post(f"{API}/auth/login", json={"email": "reset@example.com", "password": PASSWORD})
    assert bad.status_code == 401
    ok = await other_client.post(f"{API}/auth/login", json={"email": "reset@example.com", "password": "New-pass-456"})
    assert ok.status_code == 200


async def test_sessions_list_and_revoke(client: Client, other_client: Client) -> None:
    await signup(client, "multi@example.com")
    r = await other_client.post(f"{API}/auth/login", json={"email": "multi@example.com", "password": PASSWORD})
    assert r.status_code == 200
    sessions = (await client.get(f"{API}/auth/sessions")).json()
    assert len(sessions) == 2
    assert sum(s["current"] for s in sessions) == 1
    other = next(s for s in sessions if not s["current"])
    assert (await client.delete(f"{API}/auth/sessions/{other['id']}")).status_code == 204
    assert (await other_client.get(f"{API}/users/me")).status_code == 401
    assert (await client.get(f"{API}/users/me")).status_code == 200


async def test_login_rate_limit(client: Client) -> None:
    for _ in range(10):
        r = await client.post(f"{API}/auth/login", json={"email": "rl@example.com", "password": "Wrong-pass-1"})
        assert r.status_code == 401
    r = await client.post(f"{API}/auth/login", json={"email": "rl@example.com", "password": "Wrong-pass-1"})
    assert r.status_code == 429
    assert r.json()["code"] == "rate_limited"
