from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any

import asyncpg
from asyncpg import Connection as AsyncpgConnection
from sqlalchemy.exc import SQLAlchemyError

from app.core.settings import get_settings
from app.domain.exceptions.domain_errors import SqlValidationError
from app.infrastructure.postgres.pool import PostgresConnectionPool, external_postgres_pool

READ_ONLY_PREFIXES = {"SELECT", "WITH", "VALUES"}
DML_PREFIXES = {"INSERT", "UPDATE", "DELETE"}
FORBIDDEN_KEYWORDS = {
    "ALTER",
    "ANALYZE",
    "CALL",
    "CLUSTER",
    "COPY",
    "CREATE",
    "DO",
    "DROP",
    "GRANT",
    "LISTEN",
    "LOCK",
    "NOTIFY",
    "REASSIGN",
    "REFRESH",
    "REINDEX",
    "REVOKE",
    "TRUNCATE",
    "UNLISTEN",
    "VACUUM",
}


@dataclass(frozen=True, slots=True)
class ConnectionValidation:
    """Sanitized connection validation result."""

    valid: bool
    postgres_version: str
    server_version_num: int


def _lex_sql(sql: str) -> tuple[list[str], int]:
    """Extract tokens and statement separators outside literals/comments."""
    tokens: list[str] = []
    token: list[str] = []
    semicolons = 0
    index = 0
    state = "normal"
    while index < len(sql):
        char = sql[index]
        nxt = sql[index + 1] if index + 1 < len(sql) else ""
        if state == "line_comment":
            if char in "\r\n":
                state = "normal"
            index += 1
            continue
        if state == "block_comment":
            if char == "*" and nxt == "/":
                state = "normal"
                index += 2
            else:
                index += 1
            continue
        if state in {"single", "double"}:
            quote = "'" if state == "single" else '"'
            if char == quote:
                if nxt == quote:
                    index += 2
                    continue
                state = "normal"
            index += 1
            continue
        if char == "-" and nxt == "-":
            state = "line_comment"
            index += 2
            continue
        if char == "/" and nxt == "*":
            state = "block_comment"
            index += 2
            continue
        if char in {"'", '"'}:
            if token:
                tokens.append("".join(token).upper())
                token.clear()
            state = "single" if char == "'" else "double"
        elif char == ";":
            if token:
                tokens.append("".join(token).upper())
                token.clear()
            semicolons += 1
        elif char.isalnum() or char in {"_", "$"}:
            token.append(char)
        elif token:
            tokens.append("".join(token).upper())
            token.clear()
        index += 1
    if state in {"single", "double", "block_comment"}:
        raise SqlValidationError(
            code="INVALID_SQL", message="SQL contains an unterminated literal or comment."
        )
    if token:
        tokens.append("".join(token).upper())
    return tokens, semicolons


def validate_sql(sql: str, *, analyze: bool = True) -> str:
    """Validate one analyzable statement without changing its semantics."""
    normalized = sql.strip()
    if not normalized:
        raise SqlValidationError(code="INVALID_SQL", message="SQL query cannot be empty.")
    tokens, semicolons = _lex_sql(normalized)
    if not tokens:
        raise SqlValidationError(code="INVALID_SQL", message="SQL query cannot be empty.")
    first_token = tokens[0]
    allowed = READ_ONLY_PREFIXES | (DML_PREFIXES if not analyze else set())
    if first_token not in allowed:
        raise SqlValidationError(
            code="INVALID_SQL",
            message="Only read-only queries are allowed with EXPLAIN ANALYZE; DML requires EXPLAIN-only mode.",
        )
    forbidden = sorted(FORBIDDEN_KEYWORDS.intersection(tokens))
    if forbidden:
        raise SqlValidationError(
            code="INVALID_SQL", message=f"SQL contains forbidden operation: {forbidden[0]}."
        )
    if first_token == "WITH" and DML_PREFIXES.intersection(tokens):
        raise SqlValidationError(
            code="INVALID_SQL", message="Data-modifying CTEs are not supported."
        )
    trailing_semicolon = normalized.rstrip().endswith(";")
    if semicolons > (1 if trailing_semicolon else 0):
        raise SqlValidationError(
            code="INVALID_SQL", message="Multiple SQL statements are not supported."
        )
    return normalized


async def collect_explain_json(
    connection_string: str,
    sql: str,
    *,
    analyze: bool = True,
    pool: PostgresConnectionPool | None = None,
) -> list[Any]:
    """Collect a JSON plan while never executing data-changing SQL."""
    sql = validate_sql(sql, analyze=analyze)
    options = (
        "ANALYZE, BUFFERS, WAL, SETTINGS, VERBOSE, FORMAT JSON"
        if analyze
        else "SETTINGS, VERBOSE, FORMAT JSON"
    )
    explain_sql = f"EXPLAIN ({options}) {sql}"
    try:
        async with (
            (pool or external_postgres_pool).acquire(connection_string) as conn,
            conn.transaction(readonly=True),
        ):
            result = await conn.fetch(explain_sql, timeout=get_settings().postgres_explain_timeout)
        if not result:
            raise SqlValidationError(
                code="EXPLAIN_FAILED", message="Failed to retrieve EXPLAIN output."
            )
        first_row = result[0]
        if hasattr(first_row, "values"):
            values = list(first_row.values())
            value = values[0] if values else None
        elif isinstance(first_row, (list, tuple)):
            value = first_row[0] if first_row else None
        else:
            value = first_row
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except json.JSONDecodeError as exc:
                raise SqlValidationError(
                    code="EXPLAIN_FAILED", message="PostgreSQL returned malformed JSON."
                ) from exc
        if isinstance(value, (list, tuple)):
            return list(value)
        if isinstance(value, dict):
            return [value]
        raise SqlValidationError(code="EXPLAIN_FAILED", message="Unexpected EXPLAIN output format.")
    except (asyncpg.PostgresError, SQLAlchemyError) as exc:
        raise SqlValidationError(
            code="EXPLAIN_FAILED", message="PostgreSQL query analysis failed."
        ) from exc


async def collect_metadata(
    connection_string: str, *, pool: PostgresConnectionPool | None = None
) -> dict[str, Any]:
    """Collect deterministic read-only catalog metadata used by diagnostic rules."""
    try:
        async with asyncio.timeout(get_settings().postgres_metadata_timeout):
            async with (pool or external_postgres_pool).acquire(connection_string) as conn:
                return await _collect_metadata(conn)
    except (asyncpg.PostgresError, SQLAlchemyError, TimeoutError) as exc:
        raise SqlValidationError(
            code="METADATA_COLLECTION_FAILED", message="Unable to collect PostgreSQL metadata."
        ) from exc


async def _collect_metadata(conn: AsyncpgConnection) -> dict[str, Any]:
    """Collect metadata from an acquired connection."""
    async with conn.transaction(readonly=True):
        database_rows = await conn.fetch("""
            SELECT current_database() AS database_name,
                   current_setting('server_encoding') AS encoding,
                   (SELECT datcollate FROM pg_database WHERE datname = current_database()) AS collation,
                   current_setting('TimeZone') AS timezone
            """)
        extension_rows = await conn.fetch("""
            SELECT extname AS name, extversion AS version
            FROM pg_extension
            ORDER BY extname
            """)
        table_rows = await conn.fetch("""
            SELECT n.nspname AS schema_name, c.relname AS table_name,
                   c.reltuples::bigint AS estimated_rows,
                   pg_total_relation_size(c.oid)::bigint AS total_bytes,
                   s.last_analyze, s.last_autoanalyze,
                   EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - GREATEST(s.last_analyze, s.last_autoanalyze))) / 86400 AS analyze_age_days
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            LEFT JOIN pg_stat_user_tables s ON s.relid = c.oid
            WHERE c.relkind IN ('r', 'p') AND n.nspname NOT IN ('pg_catalog', 'information_schema')
            ORDER BY n.nspname, c.relname
            """)
        index_rows = await conn.fetch("""
            SELECT ns.nspname AS schema_name, tbl.relname AS table_name,
                   idx.relname AS index_name, i.indisunique AS is_unique,
                   pg_get_indexdef(i.indexrelid) AS definition,
                   COALESCE(stat.idx_scan, 0)::bigint AS scans,
                   am.amname AS index_type,
                   ARRAY(
                       SELECT pg_get_indexdef(i.indexrelid, key_position, true)
                       FROM generate_subscripts(i.indkey, 1) AS key_position
                       ORDER BY key_position
                   ) AS columns
            FROM pg_index i
            JOIN pg_class idx ON idx.oid = i.indexrelid
            JOIN pg_class tbl ON tbl.oid = i.indrelid
            JOIN pg_namespace ns ON ns.oid = tbl.relnamespace
            JOIN pg_am am ON am.oid = idx.relam
            LEFT JOIN pg_stat_user_indexes stat ON stat.indexrelid = i.indexrelid
            WHERE ns.nspname NOT IN ('pg_catalog', 'information_schema')
            ORDER BY ns.nspname, tbl.relname, idx.relname
            """)
        setting_rows = await conn.fetch(
            "SELECT name, setting FROM pg_settings " "WHERE name = ANY($1::text[]) ORDER BY name",
            [
                "work_mem",
                "max_parallel_workers_per_gather",
                "random_page_cost",
                "effective_cache_size",
            ],
        )
        column_rows = await conn.fetch("""
            SELECT table_schema AS schema_name, table_name, column_name,
                   data_type, is_nullable, ordinal_position
            FROM information_schema.columns
            WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
            ORDER BY table_schema, table_name, ordinal_position
            """)
        constraint_rows = await conn.fetch("""
            SELECT ns.nspname AS schema_name, rel.relname AS table_name,
                   con.conname AS constraint_name, con.contype AS constraint_type,
                   pg_get_constraintdef(con.oid) AS definition
            FROM pg_constraint con
            JOIN pg_class rel ON rel.oid = con.conrelid
            JOIN pg_namespace ns ON ns.oid = rel.relnamespace
            WHERE ns.nspname NOT IN ('pg_catalog', 'information_schema')
            ORDER BY ns.nspname, rel.relname, con.conname
            """)
        activity_rows = await conn.fetch("""
            SELECT state, count(*)::integer AS connection_count
            FROM pg_stat_activity
            WHERE datname = current_database()
            GROUP BY state
            ORDER BY state NULLS FIRST
            """)
        statement_rows: list[Any] = []
        statements_available = await conn.fetchval(
            "SELECT to_regclass('public.pg_stat_statements') IS NOT NULL"
        )
        if statements_available:
            statement_rows = list(await conn.fetch("""
                    SELECT queryid::text AS query_id, calls::bigint,
                           total_exec_time::double precision,
                           mean_exec_time::double precision, rows::bigint
                    FROM public.pg_stat_statements
                    WHERE dbid = (SELECT oid FROM pg_database WHERE datname = current_database())
                    ORDER BY total_exec_time DESC, queryid
                    LIMIT 100
                    """))
        tables: dict[str, dict[str, Any]] = {}
        statistics: dict[str, dict[str, Any]] = {}
        for row in table_rows:
            name = str(row["table_name"])
            tables[name] = {
                "schema": str(row["schema_name"]),
                "estimated_rows": int(row["estimated_rows"] or 0),
                "total_bytes": int(row["total_bytes"] or 0),
            }
            statistics[name] = {
                "last_analyze": row["last_analyze"],
                "last_autoanalyze": row["last_autoanalyze"],
                "analyze_age_days": (
                    float(row["analyze_age_days"]) if row["analyze_age_days"] is not None else None
                ),
            }
        indexes: dict[str, list[dict[str, Any]]] = {}
        for row in index_rows:
            indexes.setdefault(str(row["table_name"]), []).append(
                {
                    "name": str(row["index_name"]),
                    "unique": bool(row["is_unique"]),
                    "definition": str(row["definition"]),
                    "scans": int(row["scans"] or 0),
                    "type": str(row["index_type"]),
                    "columns": [str(column) for column in (row["columns"] or [])],
                }
            )
        columns: dict[str, list[dict[str, Any]]] = {}
        for row in column_rows:
            columns.setdefault(str(row["table_name"]), []).append(
                {
                    "schema": str(row["schema_name"]),
                    "name": str(row["column_name"]),
                    "data_type": str(row["data_type"]),
                    "nullable": str(row["is_nullable"]) == "YES",
                    "ordinal_position": int(row["ordinal_position"]),
                }
            )
        constraints: dict[str, list[dict[str, Any]]] = {}
        for row in constraint_rows:
            constraints.setdefault(str(row["table_name"]), []).append(
                {
                    "schema": str(row["schema_name"]),
                    "name": str(row["constraint_name"]),
                    "type": str(row["constraint_type"]),
                    "definition": str(row["definition"]),
                }
            )
        return {
            "database": dict(database_rows[0]) if database_rows else {},
            "extensions": [dict(row) for row in extension_rows],
            "tables": tables,
            "indexes": indexes,
            "statistics": statistics,
            "settings": {str(row["name"]): str(row["setting"]) for row in setting_rows},
            "columns": columns,
            "constraints": constraints,
            "runtime_statistics": {
                "activity": [dict(row) for row in activity_rows],
                "statements": [dict(row) for row in statement_rows],
                "pg_stat_statements_available": bool(statements_available),
            },
        }


async def validate_connection(
    connection_string: str, *, pool: PostgresConnectionPool | None = None
) -> ConnectionValidation:
    """Validate authentication and the supported PostgreSQL server version."""
    try:
        async with (pool or external_postgres_pool).acquire(connection_string) as conn:
            row = await conn.fetchrow(
                "SELECT current_setting('server_version') AS version, "
                "current_setting('server_version_num')::integer AS version_num"
            )
            if row is None:
                raise SqlValidationError(
                    code="CONNECTION_FAILED", message="Unable to read server version."
                )
            version_num = int(row["version_num"])
            if version_num < 170000:
                raise SqlValidationError(
                    code="UNSUPPORTED_POSTGRES_VERSION",
                    message="AutoDBA requires PostgreSQL 17 or newer.",
                )
            connect_allowed = await conn.fetchval(
                "SELECT has_database_privilege(current_user, current_database(), 'CONNECT')"
            )
            if not connect_allowed:
                raise SqlValidationError(
                    code="INSUFFICIENT_PERMISSIONS",
                    message="The PostgreSQL role lacks the required CONNECT permission.",
                )
            await conn.fetch("EXPLAIN (FORMAT JSON) SELECT 1")
            return ConnectionValidation(True, str(row["version"]), version_num)
    except (asyncpg.PostgresError, SQLAlchemyError) as exc:
        raise SqlValidationError(
            code="CONNECTION_FAILED", message="PostgreSQL connection validation failed."
        ) from exc
