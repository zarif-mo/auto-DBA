"""Maps detected symptoms to deterministic probable causes."""

from uuid import NAMESPACE_URL, uuid5

from app.domain.entities.diagnosis import Diagnosis
from app.domain.entities.diagnostic_issue import DiagnosticIssue

_CAUSES = {
    "scan": "The planner could not select a more selective access path for the observed row set.",
    "index": "The available index set does not align efficiently with the observed access pattern.",
    "join": "The selected join strategy is costly for the observed input sizes or predicates.",
    "sort": "The sort volume or available working memory made the operation expensive.",
    "statistics": "Planner statistics are stale or insufficient for reliable cardinality estimates.",
    "planner": "Estimated cardinality or cost differs materially from observed execution behavior.",
}


class DiagnosisEngine:
    """Turn rule symptoms into probable causes without hidden state."""

    def diagnose(self, issues: list[DiagnosticIssue]) -> list[Diagnosis]:
        diagnoses = []
        for issue in sorted(issues, key=lambda item: str(item.issue_id)):
            category = issue.rule_identifier.split(".", 1)[0]
            cause = _CAUSES.get(
                category,
                "The execution evidence indicates a performance pattern that warrants review.",
            )
            diagnoses.append(
                Diagnosis(
                    diagnosis_id=uuid5(
                        NAMESPACE_URL, f"autodba:diagnosis:{issue.issue_id}:{cause}"
                    ),
                    issue_id=issue.issue_id,
                    cause=cause,
                    evidence=dict(sorted(issue.evidence.items())),
                    confidence=issue.confidence.value,
                    supporting_rules=(issue.rule_identifier,),
                )
            )
        return diagnoses
