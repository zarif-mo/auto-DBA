from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.domain.entities.benchmark import BenchmarkResult
from app.infrastructure.persistence.models import ReportModel
from app.infrastructure.persistence.repositories import (
    SQLAlchemyBenchmarkRepository,
    SQLAlchemyReportRepository,
)


class FakeResult:
    def __init__(self, value):
        self._value = value

    def scalar_one_or_none(self):
        return self._value


class FakeExecuteResult:
    def __init__(self, scalars_list):
        self._scalars = scalars_list

    def scalars(self):
        class Sc:
            def __init__(self, vals):
                self._vals = vals

            def all(self):
                return self._vals

        return Sc(self._scalars)


class FakeAsyncSession:
    def __init__(self, execute_return=None):
        self._execute_return = execute_return

    async def begin(self):
        class Ctx:
            async def __aenter__(self_inner):
                return self

            async def __aexit__(self_inner, exc_type, exc, tb):
                return False

        return Ctx()

    def add(self, obj):
        # Models are plain dataclass-like; nothing needed
        pass

    async def commit(self):
        pass

    async def refresh(self, obj):
        # Simulate DB setting created_at and id if missing
        if getattr(obj, "created_at", None) is None:
            obj.created_at = datetime.now(UTC)
        return None

    async def execute(self, stmt):
        if callable(self._execute_return):
            return self._execute_return(stmt)
        return self._execute_return


@pytest.mark.asyncio
async def test_benchmark_repository_save_and_get_by_id():
    session = FakeAsyncSession()
    repo = SQLAlchemyBenchmarkRepository(session)

    domain = BenchmarkResult(
        id=uuid4(),
        analysis_id=uuid4(),
        baseline_analysis_id=uuid4(),
        optimized_analysis_id=uuid4(),
        baseline_execution_ms=100.0,
        optimized_execution_ms=50.0,
        execution_improvement_percent=50.0,
        planning_improvement_percent=0.0,
        buffer_improvement_percent=0.0,
        notes="test",
    )

    saved = await repo.save(domain)
    assert isinstance(saved, BenchmarkResult)
    assert saved.baseline_execution_ms == 100.0
    assert saved.optimized_execution_ms == 50.0
    assert saved.execution_improvement_percent == 50.0
    assert saved.created_at is not None

    # Now test get_by_id when not found
    session2 = FakeAsyncSession(execute_return=FakeResult(None))
    repo2 = SQLAlchemyBenchmarkRepository(session2)
    got = await repo2.get_by_id(uuid4())
    assert got is None


@pytest.mark.asyncio
async def test_report_repository_save_and_get():
    # Prepare a fake session that will return None for get_by_analysis_id initially
    session = FakeAsyncSession()
    repo = SQLAlchemyReportRepository(session)

    # Save a report model via the repository - repository will construct ReportModel internally
    saved = await repo.save_report(
        analysis_id=uuid4(),
        summary="summary",
        findings={"issues": 0},
        rendered_markdown="# report",
    )

    assert isinstance(saved, dict)
    assert saved["summary"] == "summary"

    # Simulate get_by_id returning a model
    sample_model = ReportModel(
        id=uuid4(),
        analysis_id=uuid4(),
        summary="s",
        findings={"a": 1},
        rendered_markdown="md",
        created_at=datetime.now(UTC),
    )

    session2 = FakeAsyncSession(execute_return=FakeResult(sample_model))
    repo2 = SQLAlchemyReportRepository(session2)
    got = await repo2.get_by_id(sample_model.id)
    assert got is not None
    assert got["reportId"] == str(sample_model.id)
