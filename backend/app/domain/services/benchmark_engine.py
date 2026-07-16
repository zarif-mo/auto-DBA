"""Pure benchmark comparison service."""

from dataclasses import dataclass

from app.domain.entities.execution_plan import ExecutionPlan


@dataclass(frozen=True, slots=True)
class BenchmarkComparison:
    execution_improvement_percent: float
    planning_improvement_percent: float
    buffer_improvement_percent: float


class BenchmarkEngine:
    """Compare two immutable execution plans."""

    def compare(self, baseline: ExecutionPlan, optimized: ExecutionPlan) -> BenchmarkComparison:
        return BenchmarkComparison(
            execution_improvement_percent=self._improvement(
                baseline.execution_time_ms, optimized.execution_time_ms
            ),
            planning_improvement_percent=self._improvement(
                baseline.planning_time_ms, optimized.planning_time_ms
            ),
            buffer_improvement_percent=self._improvement(
                self._buffers(baseline), self._buffers(optimized)
            ),
        )

    @staticmethod
    def _improvement(baseline: float | int | None, optimized: float | int | None) -> float:
        if baseline is None or optimized is None or baseline <= 0:
            return 0.0
        return round(((float(baseline) - float(optimized)) / float(baseline)) * 100.0, 4)

    @staticmethod
    def _buffers(plan: ExecutionPlan) -> int:
        return sum(
            (
                stats.shared_hit
                + stats.shared_read
                + stats.local_hit
                + stats.local_read
                + stats.temp_read
                + stats.temp_written
            )
            for operator in plan.all_operators()
            if (stats := operator.buffer_statistics) is not None
        )
