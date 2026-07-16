"""Deterministic diagnosis produced from a diagnostic symptom."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Diagnosis:
    """Probable cause and its supporting evidence for one issue."""

    diagnosis_id: UUID
    issue_id: UUID
    cause: str
    evidence: dict[str, Any]
    confidence: int
    supporting_rules: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "diagnosisId": str(self.diagnosis_id),
            "issueId": str(self.issue_id),
            "cause": self.cause,
            "evidence": self.evidence,
            "confidence": self.confidence,
            "supportingRules": list(self.supporting_rules),
        }
