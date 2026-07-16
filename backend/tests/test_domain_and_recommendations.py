"""Domain invariant, recommendation, security, and reporting tests."""

from uuid import uuid4

import pytest

from app.application.services.reporting import build_markdown_report
from app.core.postgres_url import build_postgres_dsn
from app.core.security import decrypt_password, encrypt_password
from app.domain.entities.analysis import (
    Analysis,
    AnalysisReportSummary,
    AnalysisStatus,
)
from app.domain.entities.diagnostic_issue import DiagnosticIssue
from app.domain.entities.execution_operator import BufferStatistics, ExecutionOperator
from app.domain.entities.execution_plan import ExecutionPlan
from app.domain.entities.health_report import HealthReport
from app.domain.entities.query_model import QueryModel
from app.domain.exceptions import (
    AnalysisImmutableError,
    InvalidStatusTransitionError,
    ValidationError,
)
from app.domain.services.diagnosis_engine import DiagnosisEngine
from app.domain.services.health_engine import HealthEngine
from app.domain.services.recommendation_engine import RecommendationEngine
from app.domain.value_objects import (
    Confidence,
    CostEstimate,
    ExecutionTime,
    HealthScore,
    Priority,
    Severity,
)


def operator(kind: str = "Seq Scan", **properties: object) -> ExecutionOperator:
    return ExecutionOperator(
        operator_id=uuid4(),
        operator_type=kind,
        startup_cost=0,
        total_cost=100,
        estimated_rows=1000,
        raw_properties=dict(properties),
    )


def issue(issue_type: str, rule: str, **evidence: object) -> DiagnosticIssue:
    return DiagnosticIssue(
        issue_id=uuid4(),
        issue_type=issue_type,
        severity=Severity.high(),
        priority=Priority.soon(),
        confidence=Confidence(85),
        rule_identifier=rule,
        evidence=dict(evidence),
        affected_table='odd"table',
        affected_index='odd"index',
    )


@pytest.mark.parametrize(
    ("issue_type", "rule", "expected_title"),
    [
        ("Sequential Scan", "scan.sequential_scan", "Create index"),
        ("Missing Index", "index.missing_index", "Create index"),
        ("Nested Loop Misuse", "join.nested_loop_misuse", "Review join"),
        ("Disk Sort", "sort.disk_sort", "Increase work_mem"),
        ("Outdated Statistics", "statistics.outdated", "Run ANALYZE"),
        ("Estimate Mismatch", "planner.estimate_mismatch", "Refresh statistics"),
        ("Cartesian Join", "join.cartesian_join", "Fix Cartesian"),
        ("Duplicate Index", "index.duplicate_index", "Remove duplicate"),
        ("Unused Index", "index.unused_index", "Consider dropping"),
        ("Unmapped Finding", "schema.unknown", "Review:"),
    ],
)
def test_recommendation_mappings_are_safe_and_stable(
    issue_type: str, rule: str, expected_title: str
) -> None:
    finding = issue(issue_type, rule, actualRows=50000, filterColumn='odd"column')
    plan = ExecutionPlan(operator())
    query = QueryModel.from_plan_tables("SELECT 1", ['odd"table'])
    engine = RecommendationEngine()
    first = engine.generate([finding], query, plan)[0]
    second = engine.generate([finding], query, plan)[0]
    assert expected_title in first.title
    assert first.recommendation_id == second.recommendation_id
    assert first.related_issue_ids == (finding.issue_id,)
    assert first.explanation_chain["detectedIssue"] == issue_type
    assert "expectedImprovement" in first.explanation_chain
    if first.implementation_sql:
        assert "Advisory" in first.implementation_sql or "ADVISORY" in first.implementation_sql
        assert '""' in first.implementation_sql or "SET work_mem" in first.implementation_sql


def test_recommendations_are_deduplicated() -> None:
    finding = issue("Sequential Scan", "scan.sequential_scan", actualRows=20000)
    recommendations = RecommendationEngine().generate(
        [finding, finding], QueryModel.from_sql("SELECT 1"), ExecutionPlan(operator())
    )
    assert len(recommendations) == 1


def test_diagnosis_is_deterministic_and_preserves_evidence() -> None:
    finding = issue("Sequential Scan", "scan.sequential_scan", rows=12000)
    first = DiagnosisEngine().diagnose([finding])[0]
    second = DiagnosisEngine().diagnose([finding])[0]
    assert first == second
    assert first.issue_id == finding.issue_id
    assert first.evidence == {"rows": 12000}
    assert first.to_dict()["diagnosisId"] == str(first.diagnosis_id)


def test_analysis_lifecycle_and_report_generation() -> None:
    analysis = Analysis(uuid4(), uuid4(), "SELECT 1", "fingerprint")
    analysis.start()
    analysis.transition_to(AnalysisStatus.PARSING)
    analysis.transition_to(AnalysisStatus.ANALYZING)
    plan = ExecutionPlan(operator(), planning_time_ms=1, execution_time_ms=2)
    finding = issue("Sequential Scan", "scan.sequential_scan", actualRows=10000)
    recommendations = RecommendationEngine().generate(
        [finding], QueryModel.from_sql("SELECT 1"), plan
    )
    health = HealthEngine().calculate([finding])
    report = AnalysisReportSummary(uuid4(), "summary", {})
    analysis.complete(
        QueryModel.from_sql("SELECT 1"), plan, [finding], recommendations, health, report
    )
    assert analysis.status is AnalysisStatus.COMPLETED
    summary, findings, markdown = build_markdown_report(analysis)
    assert "1 finding" in summary
    assert findings["issuesCount"] == 1
    assert "```sql\nSELECT 1\n```" in markdown
    with pytest.raises(AnalysisImmutableError):
        analysis.transition_to(AnalysisStatus.FAILED)


def test_analysis_rejects_invalid_transition_and_can_fail() -> None:
    analysis = Analysis(uuid4(), uuid4(), "SELECT 1", "fingerprint")
    with pytest.raises(InvalidStatusTransitionError):
        analysis.transition_to(AnalysisStatus.ANALYZING)
    analysis.fail("network unavailable")
    assert analysis.status is AnalysisStatus.FAILED
    assert analysis.completed_at is not None


def test_value_objects_enforce_boundaries_and_labels() -> None:
    assert Confidence.from_ratio(1, 0).value == 50
    assert Confidence.from_ratio(20, 10).value == 100
    assert str(CostEstimate(1.234)) == "1.23"
    assert str(ExecutionTime(1.2)) == "1.20ms"
    assert HealthScore.from_penalty(150).value == 0
    assert [HealthScore(value).label for value in (95, 85, 75, 55, 20)] == [
        "Excellent",
        "Good",
        "Fair",
        "Poor",
        "Critical",
    ]
    for constructor in (
        lambda: Confidence(101),
        lambda: CostEstimate(-1),
        lambda: ExecutionTime(-1),
        lambda: HealthScore(-1),
    ):
        with pytest.raises(ValueError):
            constructor()


def test_execution_tree_traversal_and_serialization() -> None:
    leaf = operator("Index Scan")
    root = ExecutionOperator(
        operator_id=uuid4(),
        operator_type="Sort",
        startup_cost=0,
        total_cost=4,
        estimated_rows=2,
        child_operators=(leaf,),
        buffer_statistics=BufferStatistics(shared_hit=3),
    )
    assert root.is_sort() and leaf.is_index_scan()
    assert [node.operator_type for node in root.breadth_first()] == ["Sort", "Index Scan"]
    assert [node.operator_type for node in root.postorder()] == ["Index Scan", "Sort"]
    assert root.to_dict()["bufferStatistics"]["shared_hit"] == 3
    plan = ExecutionPlan(root, execution_time_ms=1)
    assert plan.operator_count() == 2 and plan.has_analyze_data()
    assert plan.to_dict()["rootOperator"]["operatorType"] == "Sort"


def test_connection_password_encryption_round_trip() -> None:
    encrypted = encrypt_password("secret")
    assert encrypted != "secret"
    assert decrypt_password(encrypted) == "secret"
    with pytest.raises(ValidationError):
        encrypt_password("")
    with pytest.raises(ValidationError):
        decrypt_password("invalid-token")


def test_postgres_dsn_quotes_credentials_and_ipv6() -> None:
    dsn = build_postgres_dsn(
        username="user@tenant",
        password="p@ss:/word",
        host="2001:db8::1",
        port=5432,
        database="sales data",
        ssl_mode="require",
    )
    assert "user%40tenant:p%40ss%3A%2Fword" in dsn
    assert "@[2001:db8::1]:5432/sales%20data" in dsn
    assert dsn.endswith("sslmode=require")


def test_empty_report_and_perfect_health_are_explainable() -> None:
    analysis = Analysis(
        uuid4(), uuid4(), "SELECT 1", "fingerprint", status=AnalysisStatus.COMPLETED
    )
    analysis.health_report = HealthReport.perfect()
    summary, findings, markdown = build_markdown_report(analysis)
    assert "0 finding" in summary
    assert findings["recommendationsCount"] == 0
    assert "No enabled diagnostic rule" in markdown
    assert "No recommendation" in markdown
    assert analysis.health_report.to_dict()["databaseHealth"] == 100
