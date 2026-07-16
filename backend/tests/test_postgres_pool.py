"""Bounded external PostgreSQL pool tests without a live server."""

from types import SimpleNamespace

import pytest

from app.infrastructure.postgres import pool as pool_module
from app.infrastructure.postgres.pool import ExternalPostgresPool


def test_sqlalchemy_url_translates_sslmode_without_leaking_credentials() -> None:
    url = ExternalPostgresPool._sqlalchemy_url(
        "postgresql://user:secret@example.test:5432/db?sslmode=require"
    )
    assert url.drivername == "postgresql+asyncpg"
    assert url.query["ssl"] == "require"
    assert url.password == "secret"


@pytest.mark.asyncio
async def test_pool_reuses_engines_and_disposes_least_recently_used(monkeypatch) -> None:
    created = []

    class FakeEngine:
        def __init__(self, url):
            self.url = url
            self.dispose_count = 0

        async def dispose(self):
            self.dispose_count += 1

    def create(url, **_kwargs):
        engine = FakeEngine(url)
        created.append(engine)
        return engine

    monkeypatch.setattr(pool_module, "create_async_engine", create)
    monkeypatch.setattr(
        pool_module,
        "get_settings",
        lambda: SimpleNamespace(
            external_pool_size=2,
            external_pool_overflow=1,
            external_pool_limit=1,
            postgres_connect_timeout=5,
        ),
    )
    pool = ExternalPostgresPool()
    first = await pool._get_engine("postgresql://one/db")
    assert await pool._get_engine("postgresql://one/db") is first
    second = await pool._get_engine("postgresql://two/db")
    assert second is not first
    assert first.dispose_count == 1
    await pool.dispose()
    assert second.dispose_count == 1
