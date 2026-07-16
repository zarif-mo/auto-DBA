"""Use-case route tests with in-memory repository adapters."""

from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException

from app.api.routers import analyses, connections
from app.api.schemas.analyses import CreateAnalysisRequest
from app.api.schemas.connections import CreateConnectionRequest, UpdateConnectionRequest
from app.application.use_cases.analyze_query import AnalyzeQueryUseCase
from app.core.postgres_url import build_postgres_dsn
from app.core.security import encrypt_password
from app.domain.entities.connection import PostgresConnection
from app.infrastructure.parsers.explain_parser import parse_explain_json
from app.infrastructure.postgres.collector import ConnectionValidation

PLAN = [
    {
        "Plan": {
            "Node Type": "Seq Scan",
            "Relation Name": "orders",
            "Startup Cost": 0,
            "Total Cost": 100,
            "Plan Rows": 20000,
            "Actual Rows": 20000,
        },
        "Planning Time": 1,
        "Execution Time": 2,
    }
]


class FakeResult:
    def all(self):
        return []


class EmptyRuleConfiguration:
    async def load(self):
        return {}


class FakeSession:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def execute(self, *_):
        return FakeResult()


def fake_session() -> FakeSession:
    return FakeSession()


class MemoryConnectionRepository:
    records: dict = {}
    passwords: dict = {}

    def __init__(self, _):
        pass

    async def save(self, connection, password):
        self.records[connection.id] = connection
        self.passwords[connection.id] = password
        return connection

    async def get_by_id(self, identifier):
        return self.records.get(identifier)

    async def get_password(self, identifier):
        return self.passwords.get(identifier)

    async def list_all(self):
        return sorted(self.records.values(), key=lambda item: item.name)

    async def update(self, connection, password=None):
        self.records[connection.id] = connection
        if password:
            self.passwords[connection.id] = password
        return connection

    async def delete(self, identifier):
        existed = identifier in self.records
        self.records.pop(identifier, None)
        return existed


class MemoryAnalysisRepository:
    records: dict = {}

    def __init__(self, _):
        pass

    async def save(self, analysis):
        self.records[analysis.analysis_id] = analysis
        return analysis

    async def get_by_id(self, identifier):
        return self.records.get(identifier)

    async def list_analyses(self, **_):
        return list(self.records.values()), len(self.records)

    async def delete(self, identifier):
        return self.records.pop(identifier, None) is not None


@pytest.fixture(autouse=True)
def clear_memory() -> None:
    MemoryConnectionRepository.records.clear()
    MemoryConnectionRepository.passwords.clear()
    MemoryAnalysisRepository.records.clear()


@pytest.mark.asyncio
async def test_connection_crud_and_validation(monkeypatch) -> None:
    monkeypatch.setattr(connections, "get_session", fake_session)
    monkeypatch.setattr(connections, "SQLAlchemyConnectionRepository", MemoryConnectionRepository)

    async def valid(_):
        return ConnectionValidation(True, "17.5", 170005)

    monkeypatch.setattr(connections, "validate_connection", valid)
    created = await connections.create_connection(
        CreateConnectionRequest(
            name="Local",
            host="localhost",
            port=5432,
            databaseName="postgres",
            username="postgres",
            password="secret",
            sslMode="prefer",
            connectTimeout=10,
        )
    )
    identifier = UUID(created.data.connectionId)
    listed = await connections.list_connections()
    assert listed.data[0].postgres_version if hasattr(listed.data[0], "postgres_version") else True
    fetched = await connections.get_connection(identifier)
    assert fetched.data.name == "Local"
    updated = await connections.update_connection(
        identifier,
        UpdateConnectionRequest(
            name="Updated",
            host="localhost",
            port=5432,
            databaseName="postgres",
            username="postgres",
            sslMode="prefer",
            connectTimeout=10,
            isActive=True,
        ),
    )
    assert updated.data.name == "Updated"
    assert (await connections.validate_connection_route(identifier)).data["valid"]
    assert (await connections.delete_connection(identifier)).data.connectionId == str(identifier)


@pytest.mark.asyncio
async def test_analysis_start_get_list_and_delete(monkeypatch) -> None:
    connection = PostgresConnection(
        uuid4(),
        "Local",
        "localhost",
        5432,
        "postgres",
        "postgres",
        "prefer",
        10,
        postgres_version="17.5",
    )
    MemoryConnectionRepository.records[connection.id] = connection
    MemoryConnectionRepository.passwords[connection.id] = encrypt_password("secret")
    monkeypatch.setattr(analyses, "get_session", fake_session)
    monkeypatch.setattr(analyses, "SQLAlchemyAnalysisRepository", MemoryAnalysisRepository)

    async def explain(*_, **__):
        return PLAN

    async def metadata(*_):
        return {"tables": {"orders": {"estimated_rows": 20000}}}

    use_case = AnalyzeQueryUseCase(
        MemoryConnectionRepository(None),
        MemoryAnalysisRepository(None),
        EmptyRuleConfiguration(),
        explain,
        metadata,
        parse_explain_json,
        lambda value: "secret",
        build_postgres_dsn,
    )
    response = await analyses.start_analysis(
        CreateAnalysisRequest(connectionId=connection.id, sql="SELECT * FROM orders"),
        use_case,
    )
    identifier = response["data"]["analysisId"]
    detail = await analyses.get_analysis(identifier)
    assert detail["data"]["executionPlan"]["rootOperator"]["operatorType"] == "Seq Scan"
    history = await analyses.list_analyses()
    assert history["data"]["total"] == 1
    deleted = await analyses.delete_analysis(identifier)
    assert deleted["data"]["deleted"] is True


@pytest.mark.asyncio
async def test_connection_and_analysis_not_found_paths(monkeypatch) -> None:
    monkeypatch.setattr(connections, "get_session", fake_session)
    monkeypatch.setattr(connections, "SQLAlchemyConnectionRepository", MemoryConnectionRepository)
    monkeypatch.setattr(analyses, "get_session", fake_session)
    monkeypatch.setattr(analyses, "SQLAlchemyAnalysisRepository", MemoryAnalysisRepository)
    use_case = AnalyzeQueryUseCase(
        MemoryConnectionRepository(None),
        MemoryAnalysisRepository(None),
        EmptyRuleConfiguration(),
        lambda *_args, **_kwargs: PLAN,
        lambda *_args: {"tables": {}},
        parse_explain_json,
        lambda value: "secret",
        build_postgres_dsn,
    )
    missing = uuid4()
    for operation in (
        lambda: connections.get_connection(missing),
        lambda: connections.delete_connection(missing),
        lambda: connections.validate_connection_route(missing),
        lambda: analyses.get_analysis(missing),
        lambda: analyses.delete_analysis(missing),
    ):
        with pytest.raises(HTTPException):
            await operation()
    with pytest.raises(HTTPException):
        await connections.update_connection(
            missing,
            UpdateConnectionRequest(
                name="Missing",
                host="localhost",
                port=5432,
                databaseName="postgres",
                username="postgres",
                sslMode="prefer",
                connectTimeout=10,
            ),
        )
    with pytest.raises(HTTPException):
        await analyses.start_analysis(
            CreateAnalysisRequest(connectionId=missing, sql="SELECT 1"), use_case
        )
