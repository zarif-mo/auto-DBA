from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from sqlalchemy import text

from app.api.middleware.correlation import CorrelationIdMiddleware
from app.api.middleware.errors import register_exception_handlers
from app.api.middleware.security import SecurityMiddleware
from app.api.routers import register_routers
from app.core.logging import configure_logging
from app.core.settings import get_settings
from app.infrastructure.database.session import engine
from app.infrastructure.postgres.pool import external_postgres_pool


@asynccontextmanager
async def application_lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Verify metadata storage on startup and release every pool on shutdown."""
    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))
    try:
        yield
    finally:
        await external_postgres_pool.dispose()
        await engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    if settings.is_production and (
        settings.secret_key.get_secret_value() == "development-only-change-me"
        or settings.api_token.get_secret_value() == "development-token"
    ):
        raise RuntimeError("SECRET_KEY and API_TOKEN must be configured in production.")
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        docs_url="/docs",
        openapi_url="/openapi.json",
        lifespan=application_lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Correlation-ID"],
    )
    app.add_middleware(SecurityMiddleware)
    app.add_middleware(CorrelationIdMiddleware)
    register_exception_handlers(app)
    register_routers(app)

    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema is not None:
            return app.openapi_schema
        schema = get_openapi(
            title=app.title,
            version=app.version,
            description="Explainable, advisory PostgreSQL analysis API.",
            routes=app.routes,
        )
        components = schema.setdefault("components", {})
        components.setdefault("securitySchemes", {})["BearerAuth"] = {
            "type": "http",
            "scheme": "bearer",
        }
        for path, path_item in schema.get("paths", {}).items():
            if path in {"/api/v1/health", "/api/v1/ready"}:
                continue
            for operation in path_item.values():
                if isinstance(operation, dict) and "responses" in operation:
                    operation["security"] = [{"BearerAuth": []}]
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi  # type: ignore[method-assign]
    return app


app = create_app()
