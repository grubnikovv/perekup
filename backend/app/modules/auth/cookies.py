from fastapi import Response

from app.core.config import get_settings
from app.core.csrf import CSRF_COOKIE
from app.core.security import new_opaque_token
from app.modules.auth.deps import ACCESS_COOKIE

REFRESH_COOKIE = "refresh_token"
REFRESH_PATH = "/api/v1/auth"


def set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    s = get_settings()
    response.set_cookie(
        ACCESS_COOKIE,
        access_token,
        max_age=s.access_token_ttl_min * 60,
        httponly=True,
        secure=s.cookie_secure,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        max_age=s.refresh_token_ttl_days * 86400,
        httponly=True,
        secure=s.cookie_secure,
        samesite="lax",
        path=REFRESH_PATH,
    )
    # Readable by JS: the frontend echoes it in X-CSRF-Token (double-submit).
    response.set_cookie(
        CSRF_COOKIE,
        new_opaque_token(),
        max_age=s.refresh_token_ttl_days * 86400,
        httponly=False,
        secure=s.cookie_secure,
        samesite="lax",
        path="/",
    )


def clear_auth_cookies(response: Response) -> None:
    s = get_settings()
    response.delete_cookie(ACCESS_COOKIE, path="/", secure=s.cookie_secure, httponly=True, samesite="lax")
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_PATH, secure=s.cookie_secure, httponly=True, samesite="lax")
    response.delete_cookie(CSRF_COOKIE, path="/", secure=s.cookie_secure, samesite="lax")
