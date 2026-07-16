"""Safe PostgreSQL DSN construction."""

from urllib.parse import quote


def build_postgres_dsn(
    *, username: str, password: str, host: str, port: int, database: str, ssl_mode: str
) -> str:
    """Build a percent-encoded DSN, including bracketed IPv6 hosts."""
    normalized_host = host
    if ":" in normalized_host and not normalized_host.startswith("["):
        normalized_host = f"[{normalized_host}]"
    return (
        f"postgresql://{quote(username, safe='')}:{quote(password, safe='')}@"
        f"{normalized_host}:{port}/{quote(database, safe='')}?sslmode={ssl_mode}"
    )
