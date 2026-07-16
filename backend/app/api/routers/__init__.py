from fastapi import FastAPI

from app.api.routers.analyses import router as analyses_router
from app.api.routers.benchmarks import router as benchmarks_router
from app.api.routers.connections import router as connections_router
from app.api.routers.health import ready_router
from app.api.routers.health import router as health_router
from app.api.routers.reports import router as reports_router
from app.api.routers.rules import router as rules_router
from app.api.routers.settings import router as settings_router


def register_routers(app: FastAPI) -> None:
    app.include_router(connections_router)
    app.include_router(analyses_router)
    app.include_router(benchmarks_router)
    app.include_router(reports_router)
    app.include_router(rules_router)
    app.include_router(health_router)
    app.include_router(ready_router)
    app.include_router(settings_router)
