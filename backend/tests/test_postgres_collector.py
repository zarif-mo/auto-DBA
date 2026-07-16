"""PostgreSQL adapter tests using protocol-compatible asyncpg fakes."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime

import asyncpg
import pytest

from app.domain.exceptions import SqlValidationError
from app.infrastructure.postgres.collector import collect_metadata, validate_connection


class Transaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class FakePool:
    def __init__(self, connection=None, error=None):
        self.connection = connection
        self.error = error

    @asynccontextmanager
    async def acquire(self, _connection_string):
        if self.error is not None:
            raise self.error
        try:
            yield self.connection
        finally:
            self.connection.closed = True


class MetadataConnection:
    closed = False

    async def fetch(self, query, *args):
        if "current_database() AS database_name" in query:
            return [
                {
                    "database_name": "postgres",
                    "encoding": "UTF8",
                    "collation": "C",
                    "timezone": "UTC",
                }
            ]
        if "FROM pg_extension" in query:
            return [{"name": "plpgsql", "version": "1.0"}]
        if "FROM pg_class c" in query:
            return [
                {
                    "schema_name": "public",
                    "table_name": "orders",
                    "estimated_rows": 1200,
                    "total_bytes": 4096,
                    "last_analyze": datetime(2026, 1, 1, tzinfo=UTC),
                    "last_autoanalyze": None,
                    "analyze_age_days": 5,
                }
            ]
        if "FROM pg_index i" in query:
            return [
                {
                    "schema_name": "public",
                    "table_name": "orders",
                    "index_name": "orders_pkey",
                    "is_unique": True,
                    "definition": "CREATE UNIQUE INDEX orders_pkey ON orders (id)",
                    "scans": 8,
                    "index_type": "btree",
                    "columns": ["id"],
                }
            ]
        if "FROM pg_settings" in query:
            assert args
            return [{"name": "work_mem", "setting": "4096"}]
        if "information_schema.columns" in query:
            return [
                {
                    "schema_name": "public",
                    "table_name": "orders",
                    "column_name": "id",
                    "data_type": "bigint",
                    "is_nullable": "NO",
                    "ordinal_position": 1,
                }
            ]
        if "FROM pg_constraint" in query:
            return [
                {
                    "schema_name": "public",
                    "table_name": "orders",
                    "constraint_name": "orders_pkey",
                    "constraint_type": "p",
                    "definition": "PRIMARY KEY (id)",
                }
            ]
        if "FROM pg_stat_activity" in query:
            return [{"state": "active", "connection_count": 2}]
        if "FROM public.pg_stat_statements" in query:
            return [
                {
                    "query_id": "42",
                    "calls": 3,
                    "total_exec_time": 10.0,
                    "mean_exec_time": 3.33,
                    "rows": 9,
                }
            ]
        raise AssertionError(query)

    async def fetchval(self, _):
        return True

    def transaction(self, *, readonly):
        assert readonly is True
        return Transaction()

    async def close(self):
        self.closed = True


@pytest.mark.asyncio
async def test_collect_metadata_maps_catalog_and_runtime_sources() -> None:
    connection = MetadataConnection()
    result = await collect_metadata("postgresql://localhost/postgres", pool=FakePool(connection))
    assert result["tables"]["orders"]["estimated_rows"] == 1200
    assert result["statistics"]["orders"]["analyze_age_days"] == 5
    assert result["indexes"]["orders"][0]["unique"] is True
    assert result["columns"]["orders"][0]["name"] == "id"
    assert result["constraints"]["orders"][0]["type"] == "p"
    assert result["settings"] == {"work_mem": "4096"}
    assert result["runtime_statistics"]["statements"][0]["query_id"] == "42"
    assert result["database"]["encoding"] == "UTF8"
    assert result["extensions"][0]["name"] == "plpgsql"
    assert result["indexes"]["orders"][0]["columns"] == ["id"]
    assert connection.closed is True


class ValidationConnection:
    def __init__(self, version=170005, connect_allowed=True):
        self.version = version
        self.connect_allowed = connect_allowed
        self.explained = False
        self.closed = False

    async def fetchrow(self, _):
        return {"version": "17.5", "version_num": self.version}

    async def fetchval(self, _):
        return self.connect_allowed

    async def fetch(self, query):
        self.explained = query.startswith("EXPLAIN")
        return []

    async def close(self):
        self.closed = True


@pytest.mark.asyncio
async def test_validate_connection_checks_version_permissions_and_explain() -> None:
    connection = ValidationConnection()
    result = await validate_connection("postgresql://localhost/postgres", pool=FakePool(connection))
    assert result.valid and result.server_version_num == 170005
    assert connection.explained and connection.closed


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("connection", "code"),
    [
        (ValidationConnection(version=160000), "UNSUPPORTED_POSTGRES_VERSION"),
        (ValidationConnection(connect_allowed=False), "INSUFFICIENT_PERMISSIONS"),
    ],
)
async def test_validate_connection_rejects_unsupported_or_unprivileged_servers(
    connection, code
) -> None:
    with pytest.raises(SqlValidationError) as captured:
        await validate_connection("postgresql://localhost/postgres", pool=FakePool(connection))
    assert captured.value.code == code
    assert connection.closed


@pytest.mark.asyncio
async def test_validate_connection_translates_postgres_failures() -> None:
    with pytest.raises(SqlValidationError) as captured:
        await validate_connection(
            "postgresql://localhost/postgres",
            pool=FakePool(error=asyncpg.PostgresError("private server detail")),
        )
    assert captured.value.code == "CONNECTION_FAILED"
    assert "private server detail" not in captured.value.message
