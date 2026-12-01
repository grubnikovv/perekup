"""Fixed-window rate limiter backed by Redis."""

from collections.abc import Awaitable, Callable

from fastapi import Request

from app.core.config import Settings, get_settings
from app.core.errors import RateLimited
from app.core.redis import get_redis


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def hit(key: str, limit: int, window_sec: int = 60) -> None:
    redis = get_redis()
    full_key = f"rl:{key}"
    count = await redis.incr(full_key)
    if count == 1:
        await redis.expire(full_key, window_sec)
    if count > limit:
        raise RateLimited("Слишком много попыток. Повторите через минуту.")


def limit_by_ip(name: str, limit_of: Callable[[Settings], int]) -> Callable[[Request], Awaitable[None]]:
    """FastAPI dependency factory: limit requests per client IP per minute."""

    async def dependency(request: Request) -> None:
        settings = get_settings()
        if not settings.rate_limit_enabled:
            return
        await hit(f"{name}:{client_ip(request)}", limit_of(settings))

    return dependency
