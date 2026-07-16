"""Rule registry discovery and failure isolation tests."""

from uuid import uuid4

import pytest

from app.domain.entities.execution_operator import ExecutionOperator
from app.domain.entities.execution_plan import ExecutionPlan
from app.domain.entities.query_model import QueryModel
from app.domain.rules.base import PostgresMetadata, RuleCategory, RuleContext, RuleMetadata
from app.domain.rules.implementations.sequential_scan import SequentialScanRule
from app.domain.rules.registry import RuleRegistry, discover_rules
from app.domain.rules.scheduler import RuleScheduler


def test_registry_duplicate_lookup_and_missing_package() -> None:
    registry = RuleRegistry()
    rule = SequentialScanRule()
    registry.register(rule)
    assert registry.get(rule.metadata.identifier) is rule
    assert registry.metadata_list[0].identifier == rule.metadata.identifier
    with pytest.raises(ValueError):
        registry.register(rule)
    assert discover_rules("package.that.does.not.exist").all_rules() == []


def test_scheduler_isolates_a_failing_rule() -> None:
    class BrokenRule:
        @property
        def metadata(self):
            return RuleMetadata("scan.broken", "Broken", RuleCategory.SCAN, "1", "test")

        def evaluate(self, _):
            raise RuntimeError("expected failure")

    registry = RuleRegistry()
    registry.register(BrokenRule())
    registry.register(SequentialScanRule())
    root = ExecutionOperator(uuid4(), "Seq Scan", 0, 10, 20000, actual_rows=20000)
    context = RuleContext(QueryModel.from_sql("SELECT 1"), ExecutionPlan(root), PostgresMetadata())
    issues = RuleScheduler(registry).execute(context)
    assert [item.issue_type for item in issues] == ["Sequential Scan"]
