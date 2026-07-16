"""Health report entity."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.domain.value_objects.health_score import HealthScore


@dataclass(frozen=True, slots=True)
class HealthReport:
    """Multidimensional health metrics."""

    query_health: HealthScore
    execution_health: HealthScore
    index_health: HealthScore
    statistics_health: HealthScore
    planner_health: HealthScore
    workload_health: HealthScore
    database_health: HealthScore
    calculated_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    penalty_breakdown: tuple[tuple[str, str, float], ...] = field(default_factory=tuple)
    algorithm_version: str = "1.0.0"

    @classmethod
    def perfect(cls) -> "HealthReport":
        """Return a perfect health report."""
        perfect = HealthScore.perfect()
        return cls(
            query_health=perfect,
            execution_health=perfect,
            index_health=perfect,
            statistics_health=perfect,
            planner_health=perfect,
            workload_health=perfect,
            database_health=perfect,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "queryHealth": self.query_health.value,
            "executionHealth": self.execution_health.value,
            "indexHealth": self.index_health.value,
            "statisticsHealth": self.statistics_health.value,
            "plannerHealth": self.planner_health.value,
            "workloadHealth": self.workload_health.value,
            "databaseHealth": self.database_health.value,
            "calculatedAt": self.calculated_at.isoformat(),
            "penalties": [
                {"issueId": issue_id, "dimension": dimension, "penalty": penalty}
                for issue_id, dimension, penalty in self.penalty_breakdown
            ],
            "algorithmVersion": self.algorithm_version,
        }
