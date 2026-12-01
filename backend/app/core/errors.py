"""RFC 7807 problem details: one error format for the whole API."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

PROBLEM_CONTENT_TYPE = "application/problem+json"
ERROR_TYPE_BASE = "https://perekup.rf/errors/"


class AppError(Exception):
    status: int = 400
    code: str = "bad_request"
    title: str = "Некорректный запрос"

    def __init__(self, detail: str | None = None, *, errors: list[dict[str, Any]] | None = None) -> None:
        super().__init__(detail or self.title)
        self.detail = detail or self.title
        self.errors = errors or []


class Unauthorized(AppError):
    status, code, title = 401, "unauthorized", "Требуется вход"


class Forbidden(AppError):
    status, code, title = 403, "forbidden", "Недостаточно прав"


class NotFound(AppError):
    status, code, title = 404, "not_found", "Не найдено"


class Conflict(AppError):
    status, code, title = 409, "conflict", "Конфликт"


class RateLimited(AppError):
    status, code, title = 429, "rate_limited", "Слишком много запросов"


class IntegrationNotConfigured(AppError):
    status, code, title = 422, "integration_not_configured", "Интеграция не подключена"


def problem(
    request: Request,
    *,
    status: int,
    code: str,
    title: str,
    detail: str,
    errors: list[dict[str, Any]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = {
        "type": ERROR_TYPE_BASE + code.replace("_", "-"),
        "title": title,
        "status": status,
        "code": code,
        "detail": detail,
        "instance": request.url.path,
        "errors": errors or [],
    }
    return JSONResponse(body, status_code=status, media_type=PROBLEM_CONTENT_TYPE, headers=headers)


_HTTP_CODES = {
    401: ("unauthorized", "Требуется вход"),
    403: ("forbidden", "Недостаточно прав"),
    404: ("not_found", "Не найдено"),
    405: ("method_not_allowed", "Метод не поддерживается"),
}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        return problem(request, status=exc.status, code=exc.code, title=exc.title, detail=exc.detail, errors=exc.errors)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {"loc": [str(p) for p in e.get("loc", ())], "msg": e.get("msg", ""), "type": e.get("type", "")}
            for e in exc.errors()
        ]
        return problem(
            request,
            status=400,
            code="validation_error",
            title="Ошибка валидации",
            detail="Проверьте корректность введённых данных",
            errors=errors,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code, title = _HTTP_CODES.get(exc.status_code, ("http_error", "Ошибка"))
        return problem(request, status=exc.status_code, code=code, title=title, detail=str(exc.detail))

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_error")
        return problem(request, status=500, code="internal_error", title="Внутренняя ошибка", detail="Попробуйте позже")
