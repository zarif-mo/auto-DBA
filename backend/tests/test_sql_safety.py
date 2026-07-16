"""Safe SQL validation regression tests."""

import json
from contextlib import asynccontextmanager

import pytest

from app.domain.exceptions import SqlValidationError
from app.infrastructure.postgres.collector import collect_explain_json, validate_sql


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM orders",
        "WITH recent AS (SELECT * FROM orders) SELECT * FROM recent;",
        "SELECT 'DROP TABLE users' AS harmless_literal",
        "SELECT 1 -- ALTER TABLE ignored in comment",
    ],
)
def test_read_only_sql_is_accepted(sql: str) -> None:
    assert validate_sql(sql) == sql.strip()


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1; DELETE FROM users",
        "DROP TABLE users",
        "COPY users TO STDOUT",
        "WITH removed AS (DELETE FROM users RETURNING *) SELECT * FROM removed",
        "SELECT 'unterminated",
    ],
)
def test_unsafe_sql_is_rejected(sql: str) -> None:
    with pytest.raises(SqlValidationError):
        validate_sql(sql)


def test_dml_is_only_accepted_for_non_executing_explain() -> None:
    assert validate_sql("UPDATE users SET active = false", analyze=False).startswith("UPDATE")
    with pytest.raises(SqlValidationError):
        validate_sql("UPDATE users SET active = false", analyze=True)


@pytest.mark.asyncio
async def test_explain_collection_decodes_asyncpg_json_in_read_only_transaction() -> None:
    class Transaction:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return False

    class Connection:
        readonly = False
        closed = False

        def transaction(self, *, readonly: bool):
            self.readonly = readonly
            return Transaction()

        async def fetch(self, statement: str, *, timeout: int):
            assert statement.startswith("EXPLAIN (ANALYZE, BUFFERS, WAL, SETTINGS")
            assert timeout == 60
            return [{"QUERY PLAN": json.dumps([{"Plan": {"Node Type": "Result"}}])}]

        async def close(self):
            self.closed = True

    connection = Connection()

    class FakePool:
        @asynccontextmanager
        async def acquire(self, connection_string):
            assert connection_string.startswith("postgresql://")
            try:
                yield connection
            finally:
                connection.closed = True

    result = await collect_explain_json("postgresql://localhost/db", "SELECT 1", pool=FakePool())
    assert result[0]["Plan"]["Node Type"] == "Result"
    assert connection.readonly is True
    assert connection.closed is True
