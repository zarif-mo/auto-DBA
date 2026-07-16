"""Bounded SQLAlchemy async engine pools for external PostgreSQL servers."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from hashlib import sha256
from typing import Protocol, cast

from asyncpg import Connection as AsyncpgConnection
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.settings import get_settings


class PostgresConnectionPool(Protocol):
    """Minimal pool boundary consumed by PostgreSQL collectors."""

    def acquire(self, connection_string: str) -> AbstractAsyncContextManager[AsyncpgConnection]: ...


class ExternalPostgresPool:
    """Reuse asyncpg connections without exposing target credentials as keys."""

    def __init__(self) -> None:
        self._engines: OrderedDict[str, AsyncEngine] = OrderedDict()
        self._lock = asyncio.Lock()

    @asynccontextmanager
    async def acquire(self, connection_string: str) -> AsyncIterator[AsyncpgConnection]:
        """Acquire a driver connection and return it to its engine pool afterward."""
        engine = await self._get_engine(connection_string)
        async with engine.connect() as connection:
            raw_connection = await connection.get_raw_connection()
            yield cast(AsyncpgConnection, raw_connection.driver_connection)

    async def _get_engine(self, connection_string: str) -> AsyncEngine:
        key = sha256(connection_string.encode("utf-8")).hexdigest()
        async with self._lock:
            existing = self._engines.get(key)
            if existing is not None:
                self._engines.move_to_end(key)
                return existing
            settings = get_settings()
            engine = create_async_engine(
                self._sqlalchemy_url(connection_string),
                pool_size=settings.external_pool_size,
                max_overflow=settings.external_pool_overflow,
                pool_timeout=settings.postgres_connect_timeout,
                pool_pre_ping=True,
                connect_args={
                    "timeout": settings.postgres_connect_timeout,
                    "server_settings": {"application_name": "AutoDBA"},
                },
            )
            self._engines[key] = engine
            if len(self._engines) > settings.external_pool_limit:
                _, expired = self._engines.popitem(last=False)
                await expired.dispose()
            return engine

    async def dispose(self) -> None:
        """Close every external pool during application shutdown."""
        async with self._lock:
            engines = tuple(self._engines.values())
            self._engines.clear()
        for engine in engines:
            await engine.dispose()

    @staticmethod
    def _sqlalchemy_url(connection_string: str) -> URL:
        url = make_url(connection_string).set(drivername="postgresql+asyncpg")
        query = dict(url.query)
        ssl_mode = query.pop("sslmode", None)
        if ssl_mode is not None:
            query["ssl"] = ssl_mode
        return url.set(query=query)


external_postgres_pool = ExternalPostgresPool()
