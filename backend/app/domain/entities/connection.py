"""PostgreSQL connection entity."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass
class PostgresConnection:
    """External PostgreSQL connection definition."""

    id: UUID
    name: str
    host: str
    port: int
    database_name: str
    username: str
    ssl_mode: str
    connect_timeout: int
    is_active: bool = True
    postgres_version: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def connection_label(self) -> str:
        return f"{self.name} ({self.host}:{self.port}/{self.database_name})"
