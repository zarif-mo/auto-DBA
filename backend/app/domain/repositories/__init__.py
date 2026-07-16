"""Domain repository interfaces."""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any
from uuid import UUID

from app.domain.entities.analysis import Analysis
from app.domain.entities.benchmark import BenchmarkResult
from app.domain.entities.connection import PostgresConnection


class ConnectionRepository(ABC):
    """Persistence port for PostgreSQL connections."""

    @abstractmethod
    async def save(self, connection: PostgresConnection, password: str) -> PostgresConnection: ...

    @abstractmethod
    async def get_by_id(self, connection_id: UUID) -> PostgresConnection | None: ...

    @abstractmethod
    async def get_password(self, connection_id: UUID) -> str | None: ...

    @abstractmethod
    async def list_all(self) -> list[PostgresConnection]: ...

    @abstractmethod
    async def update(
        self, connection: PostgresConnection, password: str | None = None
    ) -> PostgresConnection: ...

    @abstractmethod
    async def delete(self, connection_id: UUID) -> bool: ...


class AnalysisRepository(ABC):
    """Persistence port for analyses."""

    @abstractmethod
    async def save(self, analysis: Analysis) -> Analysis: ...

    @abstractmethod
    async def get_by_id(self, analysis_id: UUID) -> Analysis | None: ...

    @abstractmethod
    async def list_analyses(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        connection_id: UUID | None = None,
        query_fingerprint: str | None = None,
        sort: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> tuple[list[Analysis], int]: ...

    @abstractmethod
    async def delete(self, analysis_id: UUID) -> bool: ...


class BenchmarkRepository(ABC):
    """Persistence port for benchmarks."""

    @abstractmethod
    async def save(self, benchmark: BenchmarkResult) -> BenchmarkResult: ...

    @abstractmethod
    async def get_by_id(self, benchmark_id: UUID) -> BenchmarkResult | None: ...


class ReportRepository(ABC):
    """Persistence port for reports."""

    @abstractmethod
    async def get_by_analysis_id(self, analysis_id: UUID) -> dict[str, Any] | None: ...

    @abstractmethod
    async def get_by_id(self, report_id: UUID) -> dict[str, Any] | None: ...

    @abstractmethod
    async def save_report(
        self,
        analysis_id: UUID,
        summary: str,
        findings: dict[str, Any],
        rendered_markdown: str,
    ) -> dict[str, Any]: ...
