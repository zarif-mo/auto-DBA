"""Behavioral coverage for reports, benchmarks, rules, settings, and probes."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api.routers import benchmarks, health, reports, rules, settings
from app.api.schemas.benchmarks import BenchmarkCreateRequest, BenchmarkResponse
from app.api.schemas.rules import RuleConfigurationRequest
from app.api.schemas.settings import SettingsUpdateRequest
from app.domain.entities.analysis import Analysis, AnalysisStatus
from app.domain.entities.execution_operator import ExecutionOperator
from app.domain.entities.execution_plan import ExecutionPlan
from app.infrastructure.persistence.models import ApplicationSettingModel
from app.main import app


def analysis(identifier=None, execution_ms: float = 100) -> Analysis:
    plan = ExecutionPlan(
        ExecutionOperator(uuid4(), "Result", 0, 10, 1, actual_rows=1),
        planning_time_ms=2,
        execution_time_ms=execution_ms,
    )
    return Analysis(
        identifier or uuid4(),
        uuid4(),
        "SELECT 1",
        "fingerprint",
        status=AnalysisStatus.COMPLETED,
        execution_plan=plan,
    )


class AnalysisRepo:
    values = {}

    def __init__(self, _):
        pass

    async def get_by_id(self, identifier):
        return self.values.get(identifier)


class BenchmarkRepo:
    values = {}

    def __init__(self, _):
        pass

    async def save(self, benchmark):
        self.values[benchmark.id] = benchmark
        return benchmark

    async def get_by_id(self, identifier):
        return self.values.get(identifier)


class ReportRepo:
    values = {}

    def __init__(self, _):
        pass

    async def get_by_analysis_id(self, identifier):
        return next(
            (value for value in self.values.values() if value["analysisId"] == str(identifier)),
            None,
        )

    async def get_by_id(self, identifier):
        return self.values.get(identifier)

    async def save_report(self, analysis_id, summary, findings, rendered_markdown):
        identifier = uuid4()
        value = {
            "reportId": str(identifier),
            "analysisId": str(analysis_id),
            "summary": summary,
            "findings": findings,
            "renderedMarkdown": rendered_markdown,
            "createdAt": datetime.now(UTC).isoformat(),
        }
        self.values[identifier] = value
        return value


class Session:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False


def session():
    return Session()


@pytest.fixture(autouse=True)
def clear_repositories():
    AnalysisRepo.values.clear()
    BenchmarkRepo.values.clear()
    ReportRepo.values.clear()


@pytest.mark.asyncio
async def test_benchmark_routes(monkeypatch) -> None:
    baseline, optimized = analysis(execution_ms=100), analysis(execution_ms=40)
    AnalysisRepo.values = {baseline.analysis_id: baseline, optimized.analysis_id: optimized}
    monkeypatch.setattr(benchmarks, "get_session", session)
    monkeypatch.setattr(benchmarks, "SQLAlchemyAnalysisRepository", AnalysisRepo)
    monkeypatch.setattr(benchmarks, "SQLAlchemyBenchmarkRepository", BenchmarkRepo)
    result = await benchmarks.compare_analyses(
        BenchmarkCreateRequest(
            baselineAnalysisId=baseline.analysis_id,
            optimizedAnalysisId=optimized.analysis_id,
        )
    )
    validated = BenchmarkResponse.model_validate(result)
    assert validated.data.baselineExecutionMs == 100
    assert validated.data.optimizedExecutionMs == 40
    identifier = result["data"]["benchmarkId"]
    detail = await benchmarks.get_benchmark(UUID(identifier))
    assert detail["data"]["executionImprovementPercent"] == 60
    with pytest.raises(HTTPException):
        await benchmarks.get_benchmark(uuid4())
    with pytest.raises(HTTPException):
        await benchmarks.compare_analyses(
            BenchmarkCreateRequest(baselineAnalysisId=uuid4(), optimizedAnalysisId=uuid4())
        )
    with pytest.raises(HTTPException) as duplicate:
        await benchmarks.compare_analyses(
            BenchmarkCreateRequest(
                baselineAnalysisId=baseline.analysis_id,
                optimizedAnalysisId=baseline.analysis_id,
            )
        )
    assert duplicate.value.status_code == 400

    without_plan = analysis()
    without_plan.execution_plan = None
    AnalysisRepo.values = {
        without_plan.analysis_id: without_plan,
        optimized.analysis_id: optimized,
    }
    with pytest.raises(HTTPException):
        await benchmarks.compare_analyses(
            BenchmarkCreateRequest(
                baselineAnalysisId=without_plan.analysis_id,
                optimizedAnalysisId=optimized.analysis_id,
            )
        )


@pytest.mark.asyncio
async def test_report_generation_is_immutable_and_exportable(monkeypatch) -> None:
    source = analysis()
    AnalysisRepo.values[source.analysis_id] = source
    monkeypatch.setattr(reports, "get_session", session)
    monkeypatch.setattr(reports, "SQLAlchemyAnalysisRepository", AnalysisRepo)
    monkeypatch.setattr(reports, "SQLAlchemyReportRepository", ReportRepo)
    created = await reports.generate_report(source.analysis_id)
    repeated = await reports.generate_report(source.analysis_id)
    assert created == repeated
    identifier = next(iter(ReportRepo.values))
    assert (await reports.get_report(identifier))["data"]["reportId"] == str(identifier)
    exported = await reports.export_report(identifier, format="markdown")
    assert exported.media_type == "text/markdown"
    with pytest.raises(HTTPException):
        await reports.export_report(identifier, format="pdf")
    with pytest.raises(HTTPException):
        await reports.get_report(uuid4())
    with pytest.raises(HTTPException):
        await reports.export_report(uuid4(), format="markdown")
    ReportRepo.values.clear()
    AnalysisRepo.values.clear()
    with pytest.raises(HTTPException):
        await reports.generate_report(uuid4())


class ScalarResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value


class RuleSession(Session):
    definition = None
    configuration = None

    def __init__(self):
        self.calls = 0

    async def execute(self, _):
        self.calls += 1
        value = self.definition if self.calls == 1 else self.configuration
        return ScalarResult(value)

    def add(self, value):
        if hasattr(value, "identifier"):
            self.definition = value
        else:
            self.configuration = value

    async def flush(self):
        return None

    async def commit(self):
        return None


def rule_session():
    return RuleSession()


@pytest.mark.asyncio
async def test_rule_metadata_and_configuration(monkeypatch) -> None:
    listed = await rules.list_rules()
    identifier = listed.data[0].identifier
    assert (await rules.get_rule(identifier)).data.identifier == identifier
    monkeypatch.setattr(rules, "get_session", rule_session)
    updated = await rules.update_rule(
        identifier, RuleConfigurationRequest(enabled=False, thresholds={"rows": 500})
    )
    assert updated.data.enabled is False
    with pytest.raises(HTTPException):
        await rules.get_rule("missing.rule")
    with pytest.raises(HTTPException):
        await rules.update_rule(
            "missing.rule", RuleConfigurationRequest(enabled=True, thresholds={})
        )


class ScalarCollection:
    def __init__(self, values):
        self.values = values

    def scalars(self):
        return self

    def all(self):
        return self.values


class SettingsSession(Session):
    values = {}

    async def execute(self, _):
        return ScalarCollection(list(self.values.values()))

    async def get(self, _, key):
        return self.values.get(key)

    def add(self, value):
        self.values[value.key] = value

    async def commit(self):
        return None


def settings_session():
    return SettingsSession()


@pytest.mark.asyncio
async def test_settings_and_readiness(monkeypatch) -> None:
    SettingsSession.values = {"theme": ApplicationSettingModel(key="theme", value="dark")}
    monkeypatch.setattr(settings, "get_session", settings_session)
    assert (await settings.list_settings()).data == {"theme": "dark"}
    updated = await settings.update_settings(
        SettingsUpdateRequest(values={"theme": "light", "defaultAnalysisMode": "explain"})
    )
    assert updated.data["theme"] == "light"

    @asynccontextmanager
    async def ready_session():
        class Ready:
            async def execute(self, _):
                return None

        yield Ready()

    monkeypatch.setattr("app.infrastructure.database.session.get_session", ready_session)
    assert (await health.readiness_check())["data"]["status"] == "ready"
    assert (await health.health_check())["data"]["status"] == "ok"

    @asynccontextmanager
    async def failed_session():
        raise RuntimeError("metadata unavailable")
        yield

    monkeypatch.setattr("app.infrastructure.database.session.get_session", failed_session)
    with pytest.raises(HTTPException) as unavailable:
        await health.readiness_check()
    assert unavailable.value.status_code == 503


def test_unified_not_found_and_validation_errors() -> None:
    client = TestClient(app)
    missing = client.get(
        "/api/v1/does-not-exist", headers={"Authorization": "Bearer development-token"}
    )
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"
    invalid = client.post(
        "/api/v1/analyses",
        json={"connectionId": "bad", "sql": ""},
        headers={"Authorization": "Bearer development-token"},
    )
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "VALIDATION_ERROR"
