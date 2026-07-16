"""Analyze-query application orchestration."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from time import perf_counter
from typing import Any, Protocol
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from app.application.dto.analysis import AnalyzeQueryCommand
from app.domain.entities.analysis import Analysis, AnalysisStatus, ExecutionMode
from app.domain.entities.diagnostic_issue import DiagnosticIssue
from app.domain.entities.execution_plan import ExecutionPlan
from app.domain.entities.query_model import QueryModel
from app.domain.exceptions import ConnectionNotFoundError, ValidationError
from app.domain.repositories import AnalysisRepository, ConnectionRepository
from app.domain.rules.base import PostgresMetadata, RuleConfiguration, RuleContext
from app.domain.rules.registry import discover_rules
from app.domain.services.diagnostic_engine import DiagnosticEngine
from app.domain.services.health_engine import HealthEngine
from app.domain.services.recommendation_engine import RecommendationEngine


class ExplainCollector(Protocol):
    async def __call__(
        self, connection_string: str, sql: str, *, analyze: bool = True
    ) -> list[Any]: ...


class MetadataCollector(Protocol):
    async def __call__(self, connection_string: str) -> dict[str, Any]: ...


class RuleConfigurationReader(Protocol):
    async def load(self) -> dict[str, RuleConfiguration]: ...


class AnalyzeQueryUseCase:
    """Coordinate collection, deterministic diagnostics, and persistence."""

    def __init__(
        self,
        connection_repository: ConnectionRepository,
        analysis_repository: AnalysisRepository,
        rule_configuration_reader: RuleConfigurationReader,
        explain_collector: ExplainCollector,
        metadata_collector: MetadataCollector,
        plan_parser: Callable[[Any], ExecutionPlan],
        password_decryptor: Callable[[str], str],
        dsn_builder: Callable[..., str],
    ) -> None:
        self._connections = connection_repository
        self._analyses = analysis_repository
        self._rule_configurations = rule_configuration_reader
        self._collect_explain = explain_collector
        self._collect_metadata = metadata_collector
        self._parse_plan = plan_parser
        self._decrypt_password = password_decryptor
        self._build_dsn = dsn_builder

    async def execute(self, command: AnalyzeQueryCommand) -> Analysis:
        overall_started = perf_counter()
        started_at = datetime.now(UTC)
        analysis_id = uuid4()
        connection = await self._connections.get_by_id(command.connection_id)
        if connection is None:
            raise ConnectionNotFoundError(
                code="CONNECTION_NOT_FOUND", message="Connection not found."
            )
        encrypted_password = await self._connections.get_password(command.connection_id)
        if encrypted_password is None:
            raise ValidationError(
                code="CONNECTION_PASSWORD_UNAVAILABLE",
                message="Connection password is unavailable.",
            )
        connection_url = self._build_dsn(
            username=connection.username,
            password=self._decrypt_password(encrypted_password),
            host=connection.host,
            port=connection.port,
            database=connection.database_name,
            ssl_mode=connection.ssl_mode,
        )
        explain_result = await self._collect_explain(
            connection_url, command.sql, analyze=command.analyze
        )
        metadata = self._to_metadata(await self._collect_metadata(connection_url))

        parser_started = perf_counter()
        execution_plan = self._parse_plan(explain_result)
        query_model = QueryModel.from_execution_plan(command.sql, execution_plan)
        parser_duration_ms = int((perf_counter() - parser_started) * 1000)

        diagnostic_started = perf_counter()
        issues = self._scope_issue_ids(
            DiagnosticEngine(discover_rules()).analyze(
                RuleContext(
                    query_model=query_model,
                    execution_plan=execution_plan,
                    metadata=metadata,
                    configuration=await self._rule_configurations.load(),
                )
            ),
            analysis_id,
        )
        health_report = HealthEngine().calculate(issues)
        diagnostic_duration_ms = int((perf_counter() - diagnostic_started) * 1000)

        recommendation_started = perf_counter()
        recommendations = RecommendationEngine().generate(issues, query_model, execution_plan)
        recommendation_duration_ms = int((perf_counter() - recommendation_started) * 1000)
        analysis = Analysis(
            analysis_id=analysis_id,
            connection_id=command.connection_id,
            sql_query=command.sql,
            query_fingerprint=self._fingerprint(command.sql),
            status=AnalysisStatus.COMPLETED,
            postgres_version=connection.postgres_version,
            execution_mode=(
                ExecutionMode.EXPLAIN_ANALYZE if command.analyze else ExecutionMode.EXPLAIN_ONLY
            ),
            started_at=started_at,
            completed_at=datetime.now(UTC),
            analysis_duration_ms=int((perf_counter() - overall_started) * 1000),
            parser_duration_ms=parser_duration_ms,
            diagnostic_duration_ms=diagnostic_duration_ms,
            recommendation_duration_ms=recommendation_duration_ms,
            query_model=query_model,
            execution_plan=execution_plan,
            issues=issues,
            recommendations=recommendations,
            health_report=health_report,
        )
        return await self._analyses.save(analysis)

    @staticmethod
    def _to_metadata(raw: dict[str, Any]) -> PostgresMetadata:
        return PostgresMetadata(
            tables=raw.get("tables", {}),
            indexes=raw.get("indexes", {}),
            statistics=raw.get("statistics", {}),
            settings=raw.get("settings", {}),
            constraints=raw.get("constraints", {}),
            columns=raw.get("columns", {}),
            runtime_statistics=raw.get("runtime_statistics", {}),
        )

    @staticmethod
    def _fingerprint(sql: str) -> str:
        normalized = re.sub(r"'(?:''|[^'])*'", "?", sql)
        normalized = re.sub(r"\b\d+(?:\.\d+)?\b", "?", normalized)
        normalized = " ".join(normalized.lower().split()).rstrip(";")
        return sha256(normalized.encode("utf-8")).hexdigest()

    @staticmethod
    def _scope_issue_ids(issues: list[DiagnosticIssue], analysis_id: UUID) -> list[DiagnosticIssue]:
        """Keep deterministic rule findings unique across persisted analyses."""

        return [
            replace(
                issue,
                issue_id=uuid5(
                    NAMESPACE_URL, f"autodba:analysis:{analysis_id}:issue:{issue.issue_id}"
                ),
            )
            for issue in issues
        ]
