from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException

from app.api.schemas.benchmarks import BenchmarkCreateRequest, BenchmarkResponse
from app.domain.entities.benchmark import BenchmarkResult
from app.domain.repositories import AnalysisRepository, BenchmarkRepository
from app.domain.services.benchmark_engine import BenchmarkEngine
from app.infrastructure.database.session import get_session
from app.infrastructure.persistence.repositories import (
    SQLAlchemyAnalysisRepository,
    SQLAlchemyBenchmarkRepository,
)

router = APIRouter(prefix="/api/v1/benchmarks", tags=["Benchmarks"])


def _benchmark_response(benchmark: BenchmarkResult) -> dict:
    """Serialize a benchmark consistently for both create and retrieve endpoints."""
    return {
        "success": True,
        "data": {
            "benchmarkId": str(benchmark.id),
            "analysisId": str(benchmark.analysis_id),
            "baselineAnalysisId": str(benchmark.baseline_analysis_id),
            "optimizedAnalysisId": str(benchmark.optimized_analysis_id),
            "baselineExecutionMs": benchmark.baseline_execution_ms,
            "optimizedExecutionMs": benchmark.optimized_execution_ms,
            "executionImprovementPercent": benchmark.execution_improvement_percent,
            "planningImprovementPercent": benchmark.planning_improvement_percent,
            "bufferImprovementPercent": benchmark.buffer_improvement_percent,
            "notes": benchmark.notes,
            "createdAt": benchmark.created_at.isoformat() if benchmark.created_at else None,
        },
    }


@router.post("", response_model=BenchmarkResponse)
async def compare_analyses(request: BenchmarkCreateRequest) -> dict:
    if request.baselineAnalysisId == request.optimizedAnalysisId:
        raise HTTPException(
            status_code=400,
            detail="Baseline and optimized analyses must be different.",
        )

    async with get_session() as session:
        analysis_repo: AnalysisRepository = SQLAlchemyAnalysisRepository(session)
        benchmark_repo: BenchmarkRepository = SQLAlchemyBenchmarkRepository(session)

        baseline = await analysis_repo.get_by_id(request.baselineAnalysisId)
        optimized = await analysis_repo.get_by_id(request.optimizedAnalysisId)
        if baseline is None or optimized is None:
            raise HTTPException(status_code=404, detail="One or both analyses not found.")

        if baseline.execution_plan is None or optimized.execution_plan is None:
            raise HTTPException(
                status_code=400, detail="Analyses must include execution plans for benchmarking."
            )

        baseline_exec = baseline.execution_plan.execution_time_ms or 0.0
        optimized_exec = optimized.execution_plan.execution_time_ms or 0.0
        comparison = BenchmarkEngine().compare(baseline.execution_plan, optimized.execution_plan)

        benchmark = BenchmarkResult(
            id=uuid4(),
            analysis_id=request.baselineAnalysisId,
            baseline_analysis_id=request.baselineAnalysisId,
            optimized_analysis_id=request.optimizedAnalysisId,
            baseline_execution_ms=baseline_exec,
            optimized_execution_ms=optimized_exec,
            execution_improvement_percent=comparison.execution_improvement_percent,
            planning_improvement_percent=comparison.planning_improvement_percent,
            buffer_improvement_percent=comparison.buffer_improvement_percent,
            notes="Benchmark comparison generated.",
        )
        benchmark = await benchmark_repo.save(benchmark)
        return _benchmark_response(benchmark)


@router.get("/{benchmark_id}", response_model=dict)
async def get_benchmark(benchmark_id: UUID) -> dict:
    async with get_session() as session:
        benchmark_repo: BenchmarkRepository = SQLAlchemyBenchmarkRepository(session)
        benchmark = await benchmark_repo.get_by_id(benchmark_id)
        if benchmark is None:
            raise HTTPException(status_code=404, detail="Benchmark not found.")
        return _benchmark_response(benchmark)
