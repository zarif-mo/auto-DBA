"""Builds human-readable and machine-readable explanation chains."""

from typing import Any

from app.domain.entities.diagnosis import Diagnosis
from app.domain.entities.diagnostic_issue import DiagnosticIssue
from app.domain.entities.recommendation import Recommendation


class ExplanationEngine:
    """Produce a stable trace from evidence to advisory action."""

    def explain(
        self,
        issue: DiagnosticIssue,
        diagnosis: Diagnosis,
        recommendation: Recommendation,
    ) -> dict[str, Any]:
        return {
            "detectedIssue": issue.issue_type,
            "evidence": dict(sorted(issue.evidence.items())),
            "diagnosisSummary": diagnosis.cause,
            "rationale": recommendation.rationale,
            "expectedImprovement": (
                f"Potential {recommendation.expected_impact.value.lower()} impact; "
                "validate with a representative benchmark before applying changes."
            ),
        }
