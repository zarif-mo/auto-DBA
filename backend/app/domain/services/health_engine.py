"""Health engine for multidimensional scoring."""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.domain.entities.diagnostic_issue import DiagnosticIssue
from app.domain.entities.health_report import HealthReport
from app.domain.rules.base import RuleCategory
from app.domain.value_objects.health_score import HealthScore

CATEGORY_TO_HEALTH: dict[str, str] = {
    RuleCategory.SCAN.value: "execution",
    RuleCategory.JOIN.value: "execution",
    RuleCategory.SORT.value: "execution",
    RuleCategory.INDEX.value: "index",
    RuleCategory.STATISTICS.value: "statistics",
    RuleCategory.PLANNER.value: "planner",
    RuleCategory.AGGREGATE.value: "query",
    RuleCategory.CONFIGURATION.value: "database",
}


@dataclass
class HealthEngine:
    """Calculates health scores from diagnostic issues."""

    severity_weights: dict[str, int] = field(
        default_factory=lambda: {
            "Critical": 25,
            "High": 15,
            "Medium": 8,
            "Low": 3,
            "Informational": 0,
        }
    )

    def calculate(self, issues: list[DiagnosticIssue]) -> HealthReport:
        """Compute multidimensional health report."""
        penalties: dict[str, float] = {
            "query": 0.0,
            "execution": 0.0,
            "index": 0.0,
            "statistics": 0.0,
            "planner": 0.0,
            "workload": 0.0,
            "database": 0.0,
        }
        breakdown: list[tuple[str, str, float]] = []

        for issue in issues:
            category = self._infer_category(issue.rule_identifier)
            dimension = CATEGORY_TO_HEALTH.get(category, "execution")
            base_penalty = self.severity_weights.get(str(issue.severity), 8)
            effective = issue.confidence.effective_penalty(base_penalty)
            penalties[dimension] += effective
            breakdown.append((str(issue.issue_id), dimension, round(effective, 4)))
            if dimension != "query":
                penalties["query"] += effective * 0.3

        scores = {
            key: HealthScore.from_penalty(value)
            for key, value in penalties.items()
            if key != "database"
        }
        database_value = round(
            scores["query"].value * 0.20
            + scores["execution"].value * 0.25
            + scores["index"].value * 0.20
            + scores["statistics"].value * 0.15
            + scores["planner"].value * 0.20
        )

        return HealthReport(
            query_health=scores["query"],
            execution_health=scores["execution"],
            index_health=scores["index"],
            statistics_health=scores["statistics"],
            planner_health=scores["planner"],
            workload_health=scores["workload"],
            database_health=HealthScore(database_value),
            calculated_at=datetime.now(UTC),
            penalty_breakdown=tuple(breakdown),
        )

    def _infer_category(self, rule_identifier: str) -> str:
        """Map rule identifier prefix to category."""
        prefix_map = {
            "scan": RuleCategory.SCAN.value,
            "join": RuleCategory.JOIN.value,
            "sort": RuleCategory.SORT.value,
            "index": RuleCategory.INDEX.value,
            "statistics": RuleCategory.STATISTICS.value,
            "planner": RuleCategory.PLANNER.value,
            "aggregate": RuleCategory.AGGREGATE.value,
            "config": RuleCategory.CONFIGURATION.value,
        }
        lower = rule_identifier.lower()
        for prefix, category in prefix_map.items():
            if lower.startswith(prefix):
                return category
        return RuleCategory.SCAN.value
