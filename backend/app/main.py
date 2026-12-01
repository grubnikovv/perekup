"""FastAPI application factory."""

import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request, Response

from app.core.config import get_settings
from app.core.csrf import CSRFMiddleware
from app.core.db import dispose_engine
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging, request_id_var
from app.core.redis import close_redis
from app.modules.admin.router import router as admin_router
from app.modules.auth.router import router as auth_router
from app.modules.catalog.router import router as catalog_router
from app.modules.health.router import router as health_router
from app.modules.listings.router import router as listings_router
from app.modules.organizations.router import router as organizations_router
from app.modules.sources.router import router as sources_router
from app.modules.subscriptions.router import router as subscriptions_router
from app.modules.users.router import router as users_router

API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await close_redis()
    await dispose_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    app = FastAPI(
        title="PEREKUP.RF API",
        version="0.1.0",
        description="Аналитическая платформа поиска автомобилей для перепродажи. "
        "Расчёты носят информационно-аналитический характер и не являются гарантией доходности.",
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
        lifespan=lifespan,
    )
    register_error_handlers(app)
    app.add_middleware(CSRFMiddleware)

    @app.middleware("http")
    async def request_id(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex
        token = request_id_var.set(rid)
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = rid
        return response

    api = APIRouter(prefix=API_PREFIX)
    for router in (
        health_router,
        auth_router,
        users_router,
        organizations_router,
        subscriptions_router,
        admin_router,
        catalog_router,
        listings_router,
        sources_router,
    ):
        api.include_router(router)
    app.include_router(api)
    return app


app = create_app()
