from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel


class BenchmarkCreateRequest(BaseModel):
    baselineAnalysisId: UUID
    optimizedAnalysisId: UUID


class BenchmarkData(BaseModel):
    benchmarkId: UUID
    analysisId: UUID
    baselineAnalysisId: UUID
    optimizedAnalysisId: UUID
    baselineExecutionMs: float
    optimizedExecutionMs: float
    executionImprovementPercent: float
    planningImprovementPercent: float
    bufferImprovementPercent: float
    notes: str | None = None
    createdAt: str | None = None


class BenchmarkResponse(BaseModel):
    success: bool
    data: BenchmarkData
