"""Execution plan entity."""

from dataclasses import asdict, dataclass, field
from typing import Any

from app.domain.entities.execution_operator import BufferStatistics, ExecutionOperator


@dataclass(frozen=True, slots=True)
class ExecutionPlan:
    """Parsed PostgreSQL execution plan."""

    root_operator: ExecutionOperator
    planning_time_ms: float | None = None
    execution_time_ms: float | None = None
    planning_cost: float | None = None
    execution_cost: float | None = None
    buffer_statistics: BufferStatistics | None = None
    wal_records: int | None = None
    wal_bytes: int | None = None
    planning_settings: dict[str, str] = field(default_factory=dict)
    raw_json: dict[str, Any] = field(default_factory=dict)

    def all_operators(self) -> list[ExecutionOperator]:
        """Return all operators in the plan tree."""
        return self.root_operator.all_operators()

    def operator_count(self) -> int:
        return len(self.all_operators())

    def has_analyze_data(self) -> bool:
        """Whether actual runtime metrics are present."""
        return self.execution_time_ms is not None

    def to_dict(self) -> dict[str, Any]:
        return {
            "planningTimeMs": self.planning_time_ms,
            "executionTimeMs": self.execution_time_ms,
            "planningCost": self.planning_cost,
            "executionCost": self.execution_cost,
            "bufferStatistics": asdict(self.buffer_statistics) if self.buffer_statistics else None,
            "walRecords": self.wal_records,
            "walBytes": self.wal_bytes,
            "planningSettings": self.planning_settings,
            "rootOperator": self.root_operator.to_dict(),
            "rawJson": self.raw_json,
        }
