"""Analysis repository mapping and atomic persistence tests."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.domain.entities.analysis import Analysis, AnalysisStatus, ExecutionMode
from app.domain.entities.diagnostic_issue import DiagnosticIssue
from app.domain.entities.health_report import HealthReport
from app.domain.entities.query_model import QueryModel
from app.domain.services.recommendation_engine import RecommendationEngine
from app.domain.value_objects import Confidence, Priority, Severity
from app.infrastructure.parsers.explain_parser import parse_explain_json
from app.infrastructure.persistence.models import (
    AnalysisModel,
    DiagnosticIssueModel,
    ExecutionPlanModel,
    HealthReportModel,
    RecommendationModel,
)
from app.infrastructure.persistence.repositories import SQLAlchemyAnalysisRepository

PLAN = [
    {
        "Plan": {
            "Node Type": "Seq Scan",
            "Relation Name": "orders",
            "Startup Cost": 0,
            "Total Cost": 100,
            "Plan Rows": 10000,
            "Actual Rows": 10000,
        },
        "Planning Time": 1,
        "Execution Time": 4,
    }
]


def domain_analysis() -> Analysis:
    plan = parse_explain_json(PLAN)
    issue = DiagnosticIssue(
        uuid4(),
        "Sequential Scan",
        Severity.high(),
        Priority.soon(),
        Confidence(90),
        "scan.sequential_scan",
        {"actualRows": 10000},
        affected_operator="Seq Scan",
        affected_table="orders",
        detected_at=datetime(1970, 1, 1, tzinfo=UTC),
    )
    query = QueryModel.from_execution_plan("SELECT * FROM orders", plan)
    recommendations = RecommendationEngine().generate([issue], query, plan)
    return Analysis(
        uuid4(),
        uuid4(),
        "SELECT * FROM orders",
        "fingerprint",
        status=AnalysisStatus.COMPLETED,
        postgres_version="17.5",
        execution_mode=ExecutionMode.EXPLAIN_ANALYZE,
        started_at=datetime.now(UTC),
        completed_at=datetime.now(UTC),
        query_model=query,
        execution_plan=plan,
        issues=[issue],
        recommendations=recommendations,
        health_report=HealthReport.perfect(),
    )


class Transaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False


class SaveSession:
    def __init__(self, in_transaction=False):
        self.pending = []
        self.has_transaction = in_transaction
        self.committed = False

    def in_transaction(self):
        return self.has_transaction

    async def commit(self):
        self.committed = True
        self.has_transaction = False

    def begin(self):
        return Transaction()

    def add(self, value):
        self.pending.append(value)


@pytest.mark.asyncio
@pytest.mark.parametrize("implicit_transaction", [False, True])
async def test_analysis_save_maps_complete_aggregate_atomically(implicit_transaction) -> None:
    session = SaveSession(implicit_transaction)
    source = domain_analysis()
    saved = await SQLAlchemyAnalysisRepository(session).save(source)
    assert saved is source
    assert any(isinstance(item, AnalysisModel) for item in session.pending)
    assert any(isinstance(item, ExecutionPlanModel) for item in session.pending)
    issue = next(item for item in session.pending if isinstance(item, DiagnosticIssueModel))
    recommendation = next(item for item in session.pending if isinstance(item, RecommendationModel))
    assert issue.id == source.issues[0].issue_id
    assert recommendation.issue_id == source.issues[0].issue_id
    assert recommendation.explanation_chain["detectedIssue"] == "Sequential Scan"
    assert any(isinstance(item, HealthReportModel) for item in session.pending)
    assert session.committed is implicit_transaction


class Result:
    def __init__(self, scalar=None, values=None):
        self.scalar = scalar
        self.values = values or []

    def scalar_one_or_none(self):
        return self.scalar

    def scalars(self):
        return self

    def all(self):
        return self.values


class ReadSession:
    def __init__(self, results):
        self.results = iter(results)

    async def execute(self, _):
        return next(self.results)


@pytest.mark.asyncio
async def test_analysis_get_rehydrates_complete_aggregate() -> None:
    source = domain_analysis()
    finding = source.issues[0]
    recommendation = source.recommendations[0]
    analysis_model = AnalysisModel(
        id=source.analysis_id,
        connection_id=source.connection_id,
        sql_query=source.sql_query,
        query_fingerprint=source.query_fingerprint,
        analysis_status=source.status.value,
        postgres_version="17.5",
        execution_mode=source.execution_mode.value,
        analysis_duration_ms=12,
        parser_duration_ms=1,
        diagnostic_duration_ms=2,
        recommendation_duration_ms=1,
        started_at=source.started_at,
        completed_at=source.completed_at,
    )
    plan_model = ExecutionPlanModel(
        analysis_id=source.analysis_id,
        raw_json={"explain": PLAN},
        planning_time_ms=1,
        execution_time_ms=4,
        total_cost=100,
        root_operator="Seq Scan",
    )
    issue_model = DiagnosticIssueModel(
        id=finding.issue_id,
        analysis_id=source.analysis_id,
        issue_type=finding.issue_type,
        severity=str(finding.severity),
        priority=str(finding.priority),
        confidence=finding.confidence.value,
        rule_identifier=finding.rule_identifier,
        evidence=finding.evidence,
        affected_operator=finding.affected_operator,
        affected_table=finding.affected_table,
        created_at=finding.detected_at,
    )
    recommendation_model = RecommendationModel(
        id=recommendation.recommendation_id,
        analysis_id=source.analysis_id,
        issue_id=finding.issue_id,
        related_issue_ids=[str(finding.issue_id)],
        title=recommendation.title,
        category=recommendation.category.value,
        description=recommendation.description,
        rationale=recommendation.rationale,
        confidence=recommendation.confidence.value,
        expected_impact=recommendation.expected_impact.value,
        implementation_difficulty=recommendation.implementation_difficulty.value,
        implementation_sql=recommendation.implementation_sql,
        explanation_chain=recommendation.explanation_chain,
    )
    health_model = HealthReportModel(
        analysis_id=source.analysis_id,
        query_health=100,
        execution_health=100,
        index_health=100,
        statistics_health=100,
        planner_health=100,
        workload_health=100,
        database_health=100,
        calculated_at=datetime.now(UTC),
    )
    session = ReadSession(
        [
            Result(scalar=analysis_model),
            Result(scalar=plan_model),
            Result(values=[issue_model]),
            Result(values=[recommendation_model]),
            Result(scalar=health_model),
        ]
    )
    restored = await SQLAlchemyAnalysisRepository(session).get_by_id(source.analysis_id)
    assert restored is not None
    assert restored.execution_plan.root_operator.relation_name == "orders"
    assert restored.query_model.referenced_tables == ("orders",)
    assert restored.issues[0].detected_at == finding.detected_at
    assert restored.recommendations[0].explanation_chain == recommendation.explanation_chain
    assert restored.health_report.database_health.value == 100


@pytest.mark.asyncio
async def test_analysis_get_returns_none_when_missing() -> None:
    restored = await SQLAlchemyAnalysisRepository(ReadSession([Result()])).get_by_id(uuid4())
    assert restored is None
