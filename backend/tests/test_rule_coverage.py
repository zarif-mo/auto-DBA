"""Positive and threshold coverage for diagnostic rules."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.domain.entities.execution_operator import BufferStatistics, ExecutionOperator
from app.domain.entities.execution_plan import ExecutionPlan
from app.domain.entities.query_model import QueryModel
from app.domain.rules.base import PostgresMetadata, RuleConfiguration, RuleContext
from app.domain.rules.implementations.bitmap_scan_misuse import BitmapScanMisuseRule
from app.domain.rules.implementations.cartesian_join import CartesianJoinRule
from app.domain.rules.implementations.configuration_settings import (
    DisabledParallelismRule,
    LowWorkMemRule,
)
from app.domain.rules.implementations.disk_sort import DiskSortRule
from app.domain.rules.implementations.duplicate_index import DuplicateIndexRule
from app.domain.rules.implementations.estimate_mismatch import EstimateMismatchRule
from app.domain.rules.implementations.expensive_group_by import ExpensiveGroupByRule
from app.domain.rules.implementations.expensive_hash_join import ExpensiveHashJoinRule
from app.domain.rules.implementations.inefficient_aggregate import InefficientAggregateRule
from app.domain.rules.implementations.large_sort import LargeSortRule
from app.domain.rules.implementations.large_table_scan import LargeTableScanRule
from app.domain.rules.implementations.misleading_cost import MisleadingCostRule
from app.domain.rules.implementations.missing_index import MissingIndexRule
from app.domain.rules.implementations.missing_preaggregation import MissingPreaggregationRule
from app.domain.rules.implementations.nested_loop_misuse import NestedLoopMisuseRule
from app.domain.rules.implementations.outdated_statistics import OutdatedStatisticsRule
from app.domain.rules.implementations.parallel_scan_misuse import ParallelScanMisuseRule
from app.domain.rules.implementations.poor_cardinality import PoorCardinalityEstimateRule
from app.domain.rules.implementations.redundant_sort import RedundantSortRule
from app.domain.rules.implementations.sequential_scan import SequentialScanRule
from app.domain.rules.implementations.unused_index import UnusedIndexRule


def node(kind: str, **values: object) -> ExecutionOperator:
    defaults: dict[str, object] = {
        "operator_id": uuid4(),
        "operator_type": kind,
        "startup_cost": 0,
        "total_cost": 10,
        "estimated_rows": 1000,
        "actual_rows": 1000,
        "relation_name": "orders",
    }
    defaults.update(values)
    return ExecutionOperator(**defaults)  # type: ignore[arg-type]


def context(
    root: ExecutionOperator, metadata: PostgresMetadata | None = None, configuration=None
) -> RuleContext:
    return RuleContext(
        QueryModel.from_plan_tables("SELECT * FROM orders", ["orders"]),
        ExecutionPlan(root, execution_time_ms=10),
        metadata or PostgresMetadata(),
        configuration or {},
    )


@pytest.mark.parametrize(
    ("rule", "root", "metadata"),
    [
        (
            BitmapScanMisuseRule(),
            node("Bitmap Heap Scan", raw_properties={"Rows Removed by Index Recheck": 5000}),
            None,
        ),
        (DiskSortRule(), node("Sort", raw_properties={"Sort Method": "external merge"}), None),
        (ExpensiveHashJoinRule(), node("Hash Join", total_cost=200000), None),
        (LargeSortRule(), node("Sort", actual_rows=200000), None),
        (
            PoorCardinalityEstimateRule(),
            node("Seq Scan", estimated_rows=10, actual_rows=1000),
            None,
        ),
        (
            LargeTableScanRule(),
            node("Seq Scan"),
            PostgresMetadata(tables={"orders": {"estimated_rows": 2_000_000}}),
        ),
        (MissingIndexRule(), node("Seq Scan", actual_rows=5000), PostgresMetadata(indexes={})),
        (
            UnusedIndexRule(),
            node("Result"),
            PostgresMetadata(
                indexes={"orders": [{"name": "idx_orders", "unique": False, "scans": 0}]}
            ),
        ),
        (
            DuplicateIndexRule(),
            node("Result"),
            PostgresMetadata(
                indexes={
                    "orders": [
                        {
                            "name": "idx_a",
                            "definition": "CREATE INDEX idx_a ON orders USING btree (id)",
                        },
                        {
                            "name": "idx_b",
                            "definition": "CREATE INDEX idx_b ON orders USING btree (id)",
                        },
                    ]
                }
            ),
        ),
    ],
)
def test_rules_trigger_for_positive_scenarios(rule, root, metadata) -> None:
    assert rule.evaluate(context(root, metadata)).triggered is True


def test_join_rules_trigger() -> None:
    left, right = node("Seq Scan", actual_rows=1000), node("Seq Scan", actual_rows=20_000)
    cartesian = node("Nested Loop", child_operators=(left, right), actual_rows=1_000_000)
    assert CartesianJoinRule().evaluate(context(cartesian)).triggered
    nested = node(
        "Nested Loop", child_operators=(left, right), actual_rows=1_000_000, join_filter="a.id=b.id"
    )
    assert NestedLoopMisuseRule().evaluate(context(nested)).triggered


def test_estimate_and_sequential_threshold_configuration() -> None:
    root = node("Seq Scan", estimated_rows=10, actual_rows=2000)
    estimate_id = EstimateMismatchRule().metadata.identifier
    estimate_context = context(
        root, configuration={estimate_id: RuleConfiguration(True, {"mismatchRatio": 20})}
    )
    assert EstimateMismatchRule().evaluate(estimate_context).triggered
    scan_id = SequentialScanRule().metadata.identifier
    scan_context = context(
        root, configuration={scan_id: RuleConfiguration(True, {"rowThreshold": 1000})}
    )
    assert SequentialScanRule().evaluate(scan_context).triggered


def test_outdated_statistics_and_temp_buffer_sort_trigger() -> None:
    metadata = PostgresMetadata(
        statistics={
            "orders": {
                "last_analyze": datetime(2020, 1, 1, tzinfo=UTC),
                "analyze_age_days": 30,
            }
        }
    )
    assert OutdatedStatisticsRule().evaluate(context(node("Result"), metadata)).triggered
    sort = node("Sort", raw_properties={}, buffer_statistics=BufferStatistics(temp_written=5))
    assert DiskSortRule().evaluate(context(sort)).triggered


def test_redundant_sort_rule_triggers_for_identical_keys() -> None:
    child = node("Sort", sort_key="orders.id")
    root = node("Sort", sort_key="orders.id", child_operators=(child,))
    assert RedundantSortRule().evaluate(context(root)).triggered


def test_aggregate_planner_parallel_and_configuration_rules() -> None:
    large_join = node("Hash Join", actual_rows=200000)
    aggregate = node(
        "HashAggregate",
        total_cost=200000,
        child_operators=(large_join,),
        raw_properties={"Group Key": ["customer_id"]},
    )
    assert InefficientAggregateRule().evaluate(context(aggregate)).triggered
    assert ExpensiveGroupByRule().evaluate(context(aggregate)).triggered
    assert MissingPreaggregationRule().evaluate(context(aggregate)).triggered

    parallel = node("Parallel Seq Scan", actual_rows=50)
    assert ParallelScanMisuseRule().evaluate(context(parallel)).triggered

    disk_sort = node("Sort", buffer_statistics=BufferStatistics(temp_written=8))
    low_memory = PostgresMetadata(settings={"work_mem": "4096"})
    assert LowWorkMemRule().evaluate(context(disk_sort, low_memory)).triggered

    large_scan = node("Seq Scan", actual_rows=200000)
    no_parallel = PostgresMetadata(settings={"max_parallel_workers_per_gather": "0"})
    assert DisabledParallelismRule().evaluate(context(large_scan, no_parallel)).triggered

    slow = node("Seq Scan", total_cost=10, actual_total_time=100)
    expensive = node("Index Scan", total_cost=1000, actual_total_time=10)
    root = node("Append", child_operators=(slow, expensive), actual_total_time=1)
    assert MisleadingCostRule().evaluate(context(root)).triggered
