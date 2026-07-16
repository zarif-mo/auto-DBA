"""Unified exception-to-HTTP response mapping."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_logger
from app.domain.exceptions import DomainError

logger = get_logger(__name__)


def _payload(request: Request, code: str, message: str) -> dict[str, object]:
    return {
        "success": False,
        "error": {
            "code": code,
            "message": message,
            "correlationId": getattr(request.state, "correlation_id", ""),
        },
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Register sanitized, stable error responses."""

    @app.exception_handler(RequestValidationError)
    async def request_validation_handler(
        request: Request, _: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422, content=_payload(request, "VALIDATION_ERROR", "Invalid request.")
        )

    @app.exception_handler(DomainError)
    async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=400, content=_payload(request, exc.code, exc.message))

    @app.exception_handler(SQLAlchemyError)
    async def database_error_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.error("metadata_database_error", error_type=type(exc).__name__)
        return JSONResponse(
            status_code=503,
            content=_payload(
                request, "METADATA_DATABASE_UNAVAILABLE", "Metadata database is unavailable."
            ),
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unexpected_error", error_type=type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content=_payload(request, "INTERNAL_ERROR", "An unexpected error occurred."),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        codes = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            409: "CONFLICT",
            422: "UNPROCESSABLE_ENTITY",
            503: "SERVICE_UNAVAILABLE",
        }
        message = str(exc.detail) if isinstance(exc.detail, str) else "Request failed."
        return JSONResponse(
            status_code=exc.status_code,
            content=_payload(request, codes.get(exc.status_code, "HTTP_ERROR"), message),
            headers=exc.headers,
        )
