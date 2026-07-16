"""Analysis aggregate root."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import UUID

from app.domain.entities.diagnostic_issue import DiagnosticIssue
from app.domain.entities.execution_plan import ExecutionPlan
from app.domain.entities.health_report import HealthReport
from app.domain.entities.query_model import QueryModel
from app.domain.entities.recommendation import Recommendation
from app.domain.exceptions import AnalysisImmutableError, InvalidStatusTransitionError


class AnalysisStatus(str, Enum):
    """Analysis lifecycle statuses."""

    CREATED = "CREATED"
    COLLECTING = "COLLECTING"
    PARSING = "PARSING"
    ANALYZING = "ANALYZING"
    REPORTING = "REPORTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ExecutionMode(str, Enum):
    """How the execution plan was collected."""

    EXPLAIN_ANALYZE = "EXPLAIN_ANALYZE"
    EXPLAIN_ONLY = "EXPLAIN_ONLY"


_VALID_TRANSITIONS: dict[AnalysisStatus, set[AnalysisStatus]] = {
    AnalysisStatus.CREATED: {AnalysisStatus.COLLECTING, AnalysisStatus.FAILED},
    AnalysisStatus.COLLECTING: {AnalysisStatus.PARSING, AnalysisStatus.FAILED},
    AnalysisStatus.PARSING: {AnalysisStatus.ANALYZING, AnalysisStatus.FAILED},
    AnalysisStatus.ANALYZING: {AnalysisStatus.REPORTING, AnalysisStatus.FAILED},
    AnalysisStatus.REPORTING: {AnalysisStatus.COMPLETED, AnalysisStatus.FAILED},
    AnalysisStatus.COMPLETED: set(),
    AnalysisStatus.FAILED: set(),
}


@dataclass
class AnalysisReportSummary:
    """Immutable analysis report summary."""

    report_id: UUID
    summary: str
    findings: dict[str, Any]
    generated_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class Analysis:
    """Complete analysis session aggregate root."""

    analysis_id: UUID
    connection_id: UUID
    sql_query: str
    query_fingerprint: str
    status: AnalysisStatus = AnalysisStatus.CREATED
    postgres_version: str | None = None
    execution_mode: ExecutionMode = ExecutionMode.EXPLAIN_ANALYZE
    started_at: datetime | None = None
    completed_at: datetime | None = None
    analysis_duration_ms: int = 0
    parser_duration_ms: int = 0
    diagnostic_duration_ms: int = 0
    recommendation_duration_ms: int = 0
    created_by: str | None = None
    query_model: QueryModel | None = None
    execution_plan: ExecutionPlan | None = None
    issues: list[DiagnosticIssue] = field(default_factory=list)
    recommendations: list[Recommendation] = field(default_factory=list)
    health_report: HealthReport | None = None
    report: AnalysisReportSummary | None = None
    error_message: str | None = None

    def transition_to(self, new_status: AnalysisStatus) -> None:
        """Validate and apply status transition."""
        if self.status == AnalysisStatus.COMPLETED:
            raise AnalysisImmutableError(
                code="ANALYSIS_IMMUTABLE",
                message="Completed analyses cannot be modified.",
            )
        allowed = _VALID_TRANSITIONS.get(self.status, set())
        if new_status not in allowed and new_status != AnalysisStatus.FAILED:
            raise InvalidStatusTransitionError(
                code="INVALID_STATUS_TRANSITION",
                message=f"Cannot transition from {self.status.value} to {new_status.value}.",
            )
        self.status = new_status
        if new_status == AnalysisStatus.FAILED:
            self.completed_at = datetime.now(UTC)
        if new_status == AnalysisStatus.COMPLETED:
            self.completed_at = datetime.now(UTC)
            if self.started_at:
                delta = self.completed_at - self.started_at
                self.analysis_duration_ms = int(delta.total_seconds() * 1000)

    def start(self) -> None:
        """Begin analysis collection."""
        self.started_at = datetime.now(UTC)
        self.transition_to(AnalysisStatus.COLLECTING)

    def complete(
        self,
        query_model: QueryModel,
        execution_plan: ExecutionPlan,
        issues: list[DiagnosticIssue],
        recommendations: list[Recommendation],
        health_report: HealthReport,
        report: AnalysisReportSummary,
    ) -> None:
        """Finalize analysis with results."""
        if self.status not in (
            AnalysisStatus.ANALYZING,
            AnalysisStatus.REPORTING,
        ):
            self.transition_to(AnalysisStatus.ANALYZING)
        self.query_model = query_model
        self.execution_plan = execution_plan
        self.issues = issues
        self.recommendations = recommendations
        self.health_report = health_report
        self.report = report
        self.transition_to(AnalysisStatus.REPORTING)
        self.transition_to(AnalysisStatus.COMPLETED)

    def fail(self, message: str) -> None:
        """Mark analysis as failed."""
        self.error_message = message
        self.status = AnalysisStatus.FAILED
        self.completed_at = datetime.now(UTC)
