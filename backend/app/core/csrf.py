"""Double-submit CSRF protection for cookie-authenticated, state-changing requests."""

import hmac

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.errors import ERROR_TYPE_BASE, PROBLEM_CONTENT_TYPE

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
CSRF_COOKIE = "csrf_token"
CSRF_HEADER = "x-csrf-token"
AUTH_COOKIES = ("access_token", "refresh_token")

# Endpoints that never rely on an existing cookie session.
EXEMPT_PATHS = {
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/verify-email",
    "/api/v1/auth/resend-verification",
    "/api/v1/auth/password/forgot",
    "/api/v1/auth/password/reset",
}


class CSRFMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if (
            request.method not in SAFE_METHODS
            and request.url.path not in EXEMPT_PATHS
            and any(request.cookies.get(c) for c in AUTH_COOKIES)
        ):
            cookie = request.cookies.get(CSRF_COOKIE, "")
            header = request.headers.get(CSRF_HEADER, "")
            if not cookie or not hmac.compare_digest(cookie, header):
                return JSONResponse(
                    {
                        "type": ERROR_TYPE_BASE + "csrf-failed",
                        "title": "Ошибка CSRF-защиты",
                        "status": 403,
                        "code": "csrf_failed",
                        "detail": "Обновите страницу и повторите действие",
                        "instance": request.url.path,
                        "errors": [],
                    },
                    status_code=403,
                    media_type=PROBLEM_CONTENT_TYPE,
                )
        return await call_next(request)
