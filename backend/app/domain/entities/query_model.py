"""Query model entity."""

from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.domain.entities.execution_plan import ExecutionPlan


class QueryType(str, Enum):
    """Supported SQL query types."""

    SELECT = "SELECT"
    INSERT = "INSERT"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True, slots=True)
class JoinInfo:
    """Join metadata extracted from query or plan."""

    join_type: str
    left_table: str | None
    right_table: str | None
    condition: str | None = None


@dataclass(frozen=True, slots=True)
class QueryModel:
    """Normalized business representation of a SQL query."""

    query_type: QueryType
    referenced_tables: tuple[str, ...] = field(default_factory=tuple)
    referenced_columns: tuple[str, ...] = field(default_factory=tuple)
    predicates: tuple[str, ...] = field(default_factory=tuple)
    joins: tuple[JoinInfo, ...] = field(default_factory=tuple)
    group_by: tuple[str, ...] = field(default_factory=tuple)
    order_by: tuple[str, ...] = field(default_factory=tuple)
    limit_value: int | None = None
    estimated_cost: float | None = None
    estimated_rows: float | None = None

    @classmethod
    def from_sql(cls, sql: str) -> "QueryModel":
        """Build a minimal query model from SQL text."""
        normalized = sql.strip().upper()
        query_type = QueryType.UNKNOWN
        for qt in QueryType:
            if normalized.startswith(qt.value):
                query_type = qt
                break
        return cls(query_type=query_type)

    @classmethod
    def from_plan_tables(cls, sql: str, tables: list[str]) -> "QueryModel":
        """Build query model enriched with tables from execution plan."""
        base = cls.from_sql(sql)
        return QueryModel(
            query_type=base.query_type,
            referenced_tables=tuple(sorted(set(tables))),
            referenced_columns=base.referenced_columns,
            predicates=base.predicates,
            joins=base.joins,
            group_by=base.group_by,
            order_by=base.order_by,
            limit_value=base.limit_value,
            estimated_cost=base.estimated_cost,
            estimated_rows=base.estimated_rows,
        )

    @classmethod
    def from_execution_plan(cls, sql: str, plan: "ExecutionPlan") -> "QueryModel":
        """Build searchable query semantics from normalized plan evidence."""
        operators = plan.all_operators()
        tables = tuple(sorted({op.relation_name for op in operators if op.relation_name}))
        columns = tuple(sorted({column for op in operators for column in op.output_columns}))
        predicates = tuple(
            sorted(
                {
                    predicate
                    for op in operators
                    for predicate in (
                        op.filter_expr,
                        op.index_condition,
                        op.recheck_condition,
                        op.tid_condition,
                        op.join_filter,
                        op.hash_condition,
                        op.merge_condition,
                    )
                    if predicate
                }
            )
        )
        joins = tuple(
            JoinInfo(
                join_type=op.operator_type,
                left_table=(op.child_operators[0].relation_name if op.child_operators else None),
                right_table=(
                    op.child_operators[1].relation_name if len(op.child_operators) > 1 else None
                ),
                condition=op.hash_condition or op.merge_condition or op.join_filter,
            )
            for op in operators
            if op.is_join()
        )
        group_by = tuple(
            sorted(
                {str(key) for op in operators for key in (op.raw_properties.get("Group Key") or [])}
            )
        )
        order_by = tuple(
            sorted(
                {key.strip() for op in operators if op.sort_key for key in op.sort_key.split(",")}
            )
        )
        limit_operator = next((op for op in operators if op.operator_type == "Limit"), None)
        return cls(
            query_type=cls.from_sql(sql).query_type,
            referenced_tables=tables,
            referenced_columns=columns,
            predicates=predicates,
            joins=joins,
            group_by=group_by,
            order_by=order_by,
            limit_value=(
                int(limit_operator.estimated_rows) if limit_operator is not None else None
            ),
            estimated_cost=plan.execution_cost,
            estimated_rows=plan.root_operator.estimated_rows,
        )
