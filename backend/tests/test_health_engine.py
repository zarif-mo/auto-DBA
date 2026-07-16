import uuid

from app.domain.entities.diagnostic_issue import DiagnosticIssue
from app.domain.services.health_engine import HealthEngine
from app.domain.value_objects.confidence import Confidence
from app.domain.value_objects.priority import Priority
from app.domain.value_objects.severity import Severity


def test_health_engine_computes_execution_health_for_scan_issue() -> None:
    issue = DiagnosticIssue(
        issue_id=uuid.uuid4(),
        issue_type="Sequential scan detected",
        severity=Severity.high(),
        priority=Priority.immediate(),
        confidence=Confidence(80),
        rule_identifier="scan.sequential_scan",
    )

    engine = HealthEngine()
    report = engine.calculate([issue])

    assert report.execution_health.value < 100
    assert report.query_health.value < 100
    assert report.index_health.value == 100
