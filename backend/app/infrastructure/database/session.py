from __future__ import annotations

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.settings import get_settings

settings = get_settings()

engine: AsyncEngine = create_async_engine(
    settings.resolved_database_url,
    future=True,
    echo=False,
)

async_session = async_sessionmaker(engine, expire_on_commit=False)


def get_session() -> AsyncSession:
    return async_session()
