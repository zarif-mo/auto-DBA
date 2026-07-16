from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import declarative_base

Base = declarative_base()


def utc_now() -> datetime:
    return datetime.now(UTC)


class PostgresConnectionModel(Base):
    __tablename__ = "postgres_connections"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    name = Column(String(100), nullable=False)
    host = Column(String(255), nullable=False)
    port = Column(Integer, nullable=False)
    database_name = Column(String(120), nullable=False)
    username = Column(String(120), nullable=False)
    encrypted_password = Column(Text, nullable=False)
    ssl_mode = Column(String(30), nullable=False)
    connect_timeout = Column(Integer, nullable=False)
    postgres_version = Column(String(40), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        Index("ix_postgres_connections_host", "host"),
        Index("ix_postgres_connections_database_name", "database_name"),
        Index("ix_postgres_connections_is_active", "is_active"),
    )


class AnalysisModel(Base):
    __tablename__ = "analyses"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    connection_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("postgres_connections.id", ondelete="RESTRICT"),
        nullable=False,
    )
    sql_query = Column(Text, nullable=False)
    query_fingerprint = Column(String(255), nullable=False, index=True)
    analysis_status = Column(String(30), nullable=False)
    postgres_version = Column(String(40), nullable=True)
    execution_mode = Column(String(30), nullable=False)
    analysis_duration_ms = Column(Integer, nullable=False, default=0)
    parser_duration_ms = Column(Integer, nullable=False, default=0)
    diagnostic_duration_ms = Column(Integer, nullable=False, default=0)
    recommendation_duration_ms = Column(Integer, nullable=False, default=0)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        Index("ix_analyses_connection_id", "connection_id"),
        Index("ix_analyses_status", "analysis_status"),
        Index("ix_analyses_completed_at", "completed_at"),
    )


class ExecutionPlanModel(Base):
    __tablename__ = "execution_plans"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    analysis_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("analyses.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    raw_json = Column(JSONB, nullable=False)
    planning_time_ms = Column(Float, nullable=True)
    execution_time_ms = Column(Float, nullable=True)
    total_cost = Column(Float, nullable=True)
    root_operator = Column(String(120), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)


class DiagnosticIssueModel(Base):
    __tablename__ = "diagnostic_issues"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    analysis_id = Column(
        PG_UUID(as_uuid=True), ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False
    )
    issue_type = Column(String(120), nullable=False)
    severity = Column(String(30), nullable=False)
    priority = Column(String(30), nullable=False)
    confidence = Column(SmallInteger, nullable=False)
    rule_identifier = Column(String(120), nullable=False)
    evidence = Column(JSONB, nullable=False, default=dict)
    affected_operator = Column("operator_name", String(120), nullable=True)
    affected_table = Column("relation_name", String(120), nullable=True)
    affected_index = Column(String(120), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    __table_args__ = (
        CheckConstraint("confidence BETWEEN 0 AND 100", name="ck_issue_confidence"),
        Index("ix_issues_analysis_id", "analysis_id"),
        Index("ix_issues_type", "issue_type"),
        Index("ix_issues_severity", "severity"),
        Index("ix_issues_rule_identifier", "rule_identifier"),
    )


class RecommendationModel(Base):
    __tablename__ = "recommendations"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    analysis_id = Column(
        PG_UUID(as_uuid=True), ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False
    )
    issue_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("diagnostic_issues.id", ondelete="SET NULL"),
        nullable=True,
    )
    related_issue_ids = Column(JSONB, nullable=True)
    title = Column(String(255), nullable=False)
    category = Column(String(60), nullable=False)
    description = Column(Text, nullable=False)
    rationale = Column(Text, nullable=False)
    confidence = Column(SmallInteger, nullable=False)
    expected_impact = Column(String(30), nullable=False)
    implementation_difficulty = Column(String(30), nullable=False)
    implementation_sql = Column(Text, nullable=True)
    explanation_chain = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    __table_args__ = (
        CheckConstraint("confidence BETWEEN 0 AND 100", name="ck_recommendation_confidence"),
        Index("ix_recommendations_analysis_id", "analysis_id"),
        Index("ix_recommendations_issue_id", "issue_id"),
        Index("ix_recommendations_category", "category"),
    )


class HealthReportModel(Base):
    __tablename__ = "health_reports"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    analysis_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("analyses.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    query_health = Column(SmallInteger, nullable=False)
    execution_health = Column(SmallInteger, nullable=False)
    index_health = Column(SmallInteger, nullable=False)
    statistics_health = Column(SmallInteger, nullable=False)
    planner_health = Column(SmallInteger, nullable=False)
    workload_health = Column(SmallInteger, nullable=False)
    database_health = Column(SmallInteger, nullable=False)
    calculated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    __table_args__ = tuple(
        CheckConstraint(f"{name} BETWEEN 0 AND 100", name=f"ck_health_{name}")
        for name in (
            "query_health",
            "execution_health",
            "index_health",
            "statistics_health",
            "planner_health",
            "workload_health",
            "database_health",
        )
    )


class ReportModel(Base):
    __tablename__ = "analysis_reports"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    analysis_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("analyses.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    summary = Column(Text, nullable=False)
    findings = Column(JSONB, nullable=False, default=dict)
    rendered_markdown = Column(Text, nullable=False)
    report_version = Column(String(20), nullable=False, default="1.0")
    generated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    __table_args__ = (Index("ix_analysis_reports_generated_at", "generated_at"),)


class BenchmarkResultModel(Base):
    __tablename__ = "benchmark_results"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    analysis_id = Column(
        PG_UUID(as_uuid=True), ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False
    )
    baseline_analysis_id = Column(
        PG_UUID(as_uuid=True), ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False
    )
    optimized_analysis_id = Column(
        PG_UUID(as_uuid=True), ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False
    )
    baseline_execution_ms = Column(Float, nullable=False)
    optimized_execution_ms = Column(Float, nullable=False)
    execution_improvement_percent = Column(Float, nullable=False)
    planning_improvement_percent = Column(Float, nullable=False)
    buffer_improvement_percent = Column(Float, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)


class RuleDefinitionModel(Base):
    """Persisted metadata for a discoverable executable rule."""

    __tablename__ = "rule_definitions"
    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    identifier = Column(String(120), nullable=False, unique=True)
    name = Column(String(255), nullable=False)
    category = Column(String(80), nullable=False)
    version = Column(String(20), nullable=False)
    description = Column(Text, nullable=False)
    default_enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)


class RuleConfigurationModel(Base):
    """Runtime configuration for one diagnostic rule."""

    __tablename__ = "rule_configurations"
    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    rule_definition_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("rule_definitions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    enabled = Column(Boolean, nullable=False, default=True)
    threshold_json = Column(JSONB, nullable=False, default=dict)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)


class ApplicationSettingModel(Base):
    """Global application setting persisted as JSON."""

    __tablename__ = "application_settings"
    key = Column(String(120), primary_key=True)
    value = Column(JSONB, nullable=False)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
