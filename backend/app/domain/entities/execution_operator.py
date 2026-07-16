"""Execution operator entity."""

from collections import deque
from dataclasses import asdict, dataclass, field
from typing import Any
from uuid import UUID


@dataclass(frozen=True, slots=True)
class BufferStatistics:
    """Buffer I/O statistics for an operator."""

    shared_hit: int = 0
    shared_read: int = 0
    shared_dirtied: int = 0
    shared_written: int = 0
    local_hit: int = 0
    local_read: int = 0
    local_dirtied: int = 0
    local_written: int = 0
    temp_read: int = 0
    temp_written: int = 0


@dataclass(frozen=True, slots=True)
class ExecutionOperator:
    """One node in an execution plan tree."""

    operator_id: UUID
    operator_type: str
    startup_cost: float
    total_cost: float
    estimated_rows: float
    estimated_width: int = 0
    actual_rows: float | None = None
    loops: int = 1
    actual_startup_time: float | None = None
    actual_total_time: float | None = None
    relation_name: str | None = None
    schema_name: str | None = None
    alias: str | None = None
    index_name: str | None = None
    tablespace: str | None = None
    filter_expr: str | None = None
    index_condition: str | None = None
    recheck_condition: str | None = None
    tid_condition: str | None = None
    join_filter: str | None = None
    hash_condition: str | None = None
    merge_condition: str | None = None
    sort_key: str | None = None
    output_columns: tuple[str, ...] = field(default_factory=tuple)
    parent_operator_id: UUID | None = None
    peak_memory_kb: int | None = None
    child_operators: tuple["ExecutionOperator", ...] = field(default_factory=tuple)
    buffer_statistics: BufferStatistics | None = None
    raw_properties: dict[str, Any] = field(default_factory=dict)

    def is_seq_scan(self) -> bool:
        return self.operator_type == "Seq Scan"

    def is_index_scan(self) -> bool:
        return self.operator_type in ("Index Scan", "Index Only Scan")

    def is_sort(self) -> bool:
        return self.operator_type in ("Sort", "Incremental Sort")

    def is_join(self) -> bool:
        return self.operator_type in ("Nested Loop", "Hash Join", "Merge Join")

    def all_operators(self) -> list["ExecutionOperator"]:
        """Depth-first traversal of operator tree."""
        result: list[ExecutionOperator] = [self]
        for child in self.child_operators:
            result.extend(child.all_operators())
        return result

    def breadth_first(self) -> tuple["ExecutionOperator", ...]:
        """Return nodes in deterministic breadth-first order."""
        pending = deque([self])
        result: list[ExecutionOperator] = []
        while pending:
            node = pending.popleft()
            result.append(node)
            pending.extend(node.child_operators)
        return tuple(result)

    def postorder(self) -> tuple["ExecutionOperator", ...]:
        """Return children before their parent in stable order."""
        result: list[ExecutionOperator] = []
        for child in self.child_operators:
            result.extend(child.postorder())
        result.append(self)
        return tuple(result)

    def to_dict(self) -> dict[str, Any]:
        return {
            "operatorId": str(self.operator_id),
            "operatorType": self.operator_type,
            "startupCost": self.startup_cost,
            "totalCost": self.total_cost,
            "estimatedRows": self.estimated_rows,
            "estimatedWidth": self.estimated_width,
            "actualRows": self.actual_rows,
            "loops": self.loops,
            "actualStartupTime": self.actual_startup_time,
            "actualTotalTime": self.actual_total_time,
            "relationName": self.relation_name,
            "schemaName": self.schema_name,
            "alias": self.alias,
            "indexName": self.index_name,
            "tablespace": self.tablespace,
            "filterExpr": self.filter_expr,
            "indexCondition": self.index_condition,
            "recheckCondition": self.recheck_condition,
            "tidCondition": self.tid_condition,
            "joinFilter": self.join_filter,
            "hashCondition": self.hash_condition,
            "mergeCondition": self.merge_condition,
            "sortKey": self.sort_key,
            "outputColumns": list(self.output_columns),
            "parentOperatorId": (str(self.parent_operator_id) if self.parent_operator_id else None),
            "peakMemoryKb": self.peak_memory_kb,
            "bufferStatistics": asdict(self.buffer_statistics) if self.buffer_statistics else None,
            "childOperators": [child.to_dict() for child in self.child_operators],
            "rawProperties": self.raw_properties,
        }
