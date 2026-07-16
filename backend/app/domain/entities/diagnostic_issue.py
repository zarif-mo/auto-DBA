"""Diagnostic issue entity."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.domain.value_objects.confidence import Confidence
from app.domain.value_objects.priority import Priority
from app.domain.value_objects.severity import Severity


@dataclass(frozen=True, slots=True)
class DiagnosticIssue:
    """Detected performance issue."""

    issue_id: UUID
    issue_type: str
    severity: Severity
    priority: Priority
    confidence: Confidence
    rule_identifier: str
    evidence: dict[str, Any] = field(default_factory=dict)
    affected_operator: str | None = None
    affected_table: str | None = None
    affected_index: str | None = None
    detected_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_dict(self) -> dict[str, Any]:
        return {
            "issueId": str(self.issue_id),
            "issueType": self.issue_type,
            "severity": str(self.severity),
            "priority": str(self.priority),
            "confidence": self.confidence.value,
            "ruleIdentifier": self.rule_identifier,
            "evidence": self.evidence,
            "affectedOperator": self.affected_operator,
            "affectedTable": self.affected_table,
            "affectedIndex": self.affected_index,
            "detectedAt": self.detected_at.isoformat(),
        }
