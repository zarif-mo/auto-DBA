"""Benchmark result entity."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class BenchmarkResult:
    """Comparison between baseline and optimized analyses."""

    id: UUID
    analysis_id: UUID
    baseline_analysis_id: UUID
    optimized_analysis_id: UUID
    baseline_execution_ms: float
    optimized_execution_ms: float
    execution_improvement_percent: float
    planning_improvement_percent: float
    buffer_improvement_percent: float
    notes: str | None = None
    created_at: datetime | None = None
