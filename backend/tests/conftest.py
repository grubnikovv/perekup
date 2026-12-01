"""Test fixtures: a dedicated Postgres database migrated with Alembic, Redis DB 15, in-memory email."""

import os
import re
from collections.abc import AsyncIterator
from typing import Any

os.environ.setdefault("APP_ENV", "test")
os.environ["EMAIL_BACKEND"] = "memory"
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")
os.environ.setdefault(
    "DATABASE_URL",
    os.environ.get("TEST_DATABASE_URL", "postgresql+asyncpg://perekup:perekup@localhost:5432/perekup_test"),
)
os.environ["AUTH_REQUIRE_EMAIL_VERIFICATION"] = "true"
os.environ["RATE_LIMIT_ENABLED"] = "true"
os.environ["APP_BASE_URL"] = "http://test"
os.environ["TASKS_INLINE"] = "true"
os.environ["DEMO_MODE_ENABLED"] = "true"

import asyncpg
import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import get_sessionmaker
from app.core.redis import get_redis
from app.db_models import metadata
from app.main import create_app
from app.modules.notifications.email import outbox

REFERENCE_TABLES = {
    "plans",
    "sources",
    "regions",
    "cities",
    "catalog_makes",
    "catalog_models",
    "catalog_generations",
    "catalog_aliases",
}
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASSWORD = "Secret-pass-123"


async def _ensure_database(url: str) -> None:
    dsn = url.replace("postgresql+asyncpg://", "postgresql://")
    base, db_name = dsn.rsplit("/", 1)
    conn = await asyncpg.connect(base + "/postgres")
    try:
        exists = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", db_name)
        if not exists:
            await conn.execute(f'CREATE DATABASE "{db_name}"')
    finally:
        await conn.close()


@pytest.fixture(scope="session", autouse=True)
async def _database() -> AsyncIterator[None]:
    url = get_settings().database_url
    await _ensure_database(url)
    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "migrations"))
    cfg.attributes["database_url"] = url
    # Alembic's env runs its own event loop, so execute it in a worker thread.
    import asyncio

    await asyncio.to_thread(command.upgrade, cfg, "head")
    from app.modules.catalog.seed import seed_catalog, seed_geo
    from app.modules.catalog.service import invalidate_index
    from app.modules.sources.registry import ensure_sources

    async with get_sessionmaker()() as session:
        await seed_geo(session)
        await seed_catalog(session)
        await session.commit()
    async with get_sessionmaker()() as session:
        await ensure_sources(session)
        await session.commit()
    invalidate_index()
    return


@pytest.fixture(autouse=True)
async def _clean_state() -> AsyncIterator[None]:
    # Reference data (plans, catalog, geography) survives between tests.
    tables = ", ".join(t.name for t in metadata.sorted_tables if t.name not in REFERENCE_TABLES)
    async with get_sessionmaker()() as session:
        await session.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
        await session.commit()
    await get_redis().flushdb()
    outbox.clear()
    return


class Client(httpx.AsyncClient):
    """Test client that behaves like the browser frontend: echoes the CSRF cookie in a header."""

    async def request(self, method: str, url: Any, **kwargs: Any) -> httpx.Response:  # type: ignore[override]
        csrf = self.cookies.get("csrf_token")
        if csrf and method.upper() not in {"GET", "HEAD", "OPTIONS"}:
            headers = dict(kwargs.pop("headers", None) or {})
            headers.setdefault("X-CSRF-Token", csrf)
            kwargs["headers"] = headers
        return await super().request(method, url, **kwargs)


@pytest.fixture(scope="session")
def app() -> Any:
    return create_app()


def make_client(app: Any) -> Client:
    return Client(transport=httpx.ASGITransport(app=app), base_url="http://test")


@pytest.fixture
async def client(app: Any) -> AsyncIterator[Client]:
    async with make_client(app) as c:
        yield c


@pytest.fixture
async def other_client(app: Any) -> AsyncIterator[Client]:
    async with make_client(app) as c:
        yield c


def last_token(kind: str, to: str | None = None) -> str:
    """Pull the token from the last email whose link contains `kind` (e.g. 'verify-email')."""
    for message in reversed(outbox):
        if to is not None and message.to.lower() != to.lower():
            continue
        match = re.search(rf"/{kind}\?token=([\w-]+)", message.text)
        if match:
            return match.group(1)
    raise AssertionError(f"no '{kind}' email found")


async def register(client: Client, email: str, password: str = PASSWORD, **extra: Any) -> httpx.Response:
    payload = {"email": email, "password": password, "accept_terms": True, "accept_pdn": True, **extra}
    return await client.post("/api/v1/auth/register", json=payload)


async def grant_plan(email: str, code: str) -> None:
    """Assign a plan directly in the DB (payments arrive at stage 9)."""
    from sqlalchemy import select

    from app.modules.subscriptions.public import assign_plan
    from app.modules.users.public import User

    async with get_sessionmaker()() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None, email
        await assign_plan(session, user.id, code)
        await session.commit()


async def signup(client: Client, email: str, password: str = PASSWORD) -> dict[str, Any]:
    """Register, verify email and log in. Returns the user JSON."""
    r = await register(client, email, password)
    assert r.status_code == 201, r.text
    r = await client.post("/api/v1/auth/verify-email", json={"token": last_token("verify-email", email)})
    assert r.status_code == 200, r.text
    r = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    data: dict[str, Any] = r.json()
    return data


async def signup_business(client: Client, email: str) -> dict[str, Any]:
    """Sign up and give the account the BUSINESS plan (teams)."""
    user = await signup(client, email)
    await grant_plan(email, "BUSINESS")
    return user
