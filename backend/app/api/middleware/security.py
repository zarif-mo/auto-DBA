"""Bearer authentication and secure response headers."""

from __future__ import annotations

import secrets

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.core.settings import get_settings

PUBLIC_PATHS = {"/docs", "/openapi.json", "/api/v1/openapi.json", "/api/v1/health", "/api/v1/ready"}


class SecurityMiddleware(BaseHTTPMiddleware):
    """Enforce the Version 1 bearer token and standard security headers."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        settings = get_settings()
        if (
            settings.authentication_enabled
            and request.method != "OPTIONS"
            and request.url.path not in PUBLIC_PATHS
        ):
            authorization = request.headers.get("Authorization", "")
            expected = f"Bearer {settings.api_token.get_secret_value()}"
            if not secrets.compare_digest(authorization, expected):
                correlation_id = getattr(request.state, "correlation_id", "")
                unauthorized_response = JSONResponse(
                    status_code=401,
                    content={
                        "success": False,
                        "error": {
                            "code": "AUTHENTICATION_REQUIRED",
                            "message": "A valid bearer token is required.",
                            "correlationId": correlation_id,
                        },
                    },
                    headers={"WWW-Authenticate": "Bearer"},
                )
                self._add_security_headers(unauthorized_response)
                return unauthorized_response
        response = await call_next(request)
        self._add_security_headers(response)
        return response

    @staticmethod
    def _add_security_headers(response: Response) -> None:
        """Apply browser hardening headers to every response path."""
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
