"""Determinism, API security, and benchmark tests."""

from fastapi.testclient import TestClient

from app.domain.entities.query_model import QueryModel
from app.domain.rules.base import PostgresMetadata, RuleContext
from app.domain.rules.registry import discover_rules
from app.domain.services.benchmark_engine import BenchmarkEngine
from app.domain.services.diagnostic_engine import DiagnosticEngine
from app.infrastructure.parsers.explain_parser import parse_explain_json
from app.main import app

PLAN = [
    {
        "Plan": {
            "Node Type": "Seq Scan",
            "Relation Name": "orders",
            "Startup Cost": 0,
            "Total Cost": 20000,
            "Plan Rows": 50000,
            "Actual Rows": 50000,
            "Actual Loops": 1,
        },
        "Planning Time": 1.0,
        "Execution Time": 100.0,
    }
]


def test_parser_and_rules_are_deterministic() -> None:
    first_plan = parse_explain_json(PLAN)
    second_plan = parse_explain_json(PLAN)
    assert first_plan.root_operator.operator_id == second_plan.root_operator.operator_id
    context = RuleContext(
        query_model=QueryModel.from_plan_tables("SELECT * FROM orders", ["orders"]),
        execution_plan=first_plan,
        metadata=PostgresMetadata(tables={"orders": {"estimated_rows": 50000}}),
    )
    engine = DiagnosticEngine(discover_rules())
    first = engine.analyze(context)
    second = engine.analyze(context)
    assert [item.to_dict() for item in first] == [item.to_dict() for item in second]


def test_benchmark_engine_calculates_execution_delta() -> None:
    baseline = parse_explain_json(PLAN)
    optimized_raw = [{**PLAN[0], "Execution Time": 50.0, "Planning Time": 0.5}]
    optimized = parse_explain_json(optimized_raw)
    comparison = BenchmarkEngine().compare(baseline, optimized)
    assert comparison.execution_improvement_percent == 50.0
    assert comparison.planning_improvement_percent == 50.0


def test_health_and_openapi_are_public_but_api_is_authenticated() -> None:
    client = TestClient(app)
    assert client.get("/api/v1/health").status_code == 200
    docs = client.get("/docs")
    assert docs.status_code == 200
    assert "Swagger UI" in docs.text
    openapi = client.get("/openapi.json")
    assert openapi.status_code == 200
    assert openapi.json()["components"]["securitySchemes"]["BearerAuth"]["scheme"] == "bearer"
    unauthorized = client.get("/api/v1/rules")
    assert unauthorized.status_code == 401
    assert unauthorized.headers["x-content-type-options"] == "nosniff"
    preflight = client.options(
        "/api/v1/analyses",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization,Content-Type",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == "http://localhost:5173"
    authorized = client.get("/api/v1/rules", headers={"Authorization": "Bearer development-token"})
    assert authorized.status_code == 200
    assert authorized.json()["success"] is True
