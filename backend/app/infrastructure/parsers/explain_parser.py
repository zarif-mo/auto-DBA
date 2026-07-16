from __future__ import annotations

from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from app.domain.entities.execution_operator import BufferStatistics, ExecutionOperator
from app.domain.entities.execution_plan import ExecutionPlan
from app.domain.exceptions.domain_errors import ParserError


def _extract_buffer_statistics(plan: dict[str, Any]) -> BufferStatistics:
    def metric(name: str) -> int:
        return int(plan.get(f"{name} Blocks", plan.get(name, 0)) or 0)

    stats = {
        "shared_hit": metric("Shared Hit"),
        "shared_read": metric("Shared Read"),
        "shared_dirtied": metric("Shared Dirtied"),
        "shared_written": metric("Shared Written"),
        "local_hit": metric("Local Hit"),
        "local_read": metric("Local Read"),
        "local_dirtied": metric("Local Dirtied"),
        "local_written": metric("Local Written"),
        "temp_read": metric("Temp Read"),
        "temp_written": metric("Temp Written"),
    }
    return BufferStatistics(**stats)


def _normalize_operator(
    plan: dict[str, Any], path: str = "0", parent_operator_id: UUID | None = None
) -> ExecutionOperator:
    try:
        operator_id = uuid5(NAMESPACE_URL, f"autodba:execution-operator:{path}")
        operator_type = plan.get("Node Type", "Unknown")
        startup_cost = float(plan.get("Startup Cost", 0.0) or 0.0)
        total_cost = float(plan.get("Total Cost", 0.0) or 0.0)
        estimated_rows = float(plan.get("Plan Rows", 0.0) or 0.0)
        estimated_width = int(plan.get("Plan Width", 0) or 0)
        actual_rows = plan.get("Actual Rows")
        actual_rows = float(actual_rows) if actual_rows is not None else None
        loops = int(plan.get("Actual Loops", 1) or 1)
        actual_startup_time = plan.get("Actual Startup Time")
        actual_total_time = plan.get("Actual Total Time")
        if actual_startup_time is not None:
            actual_startup_time = float(actual_startup_time)
        if actual_total_time is not None:
            actual_total_time = float(actual_total_time)
        relation_name = plan.get("Relation Name")
        schema_name = plan.get("Schema")
        alias = plan.get("Alias")
        index_name = plan.get("Index Name")
        tablespace = plan.get("Table Space")
        sort_key = ", ".join(plan.get("Sort Key", []) or []) if plan.get("Sort Key") else None
        filter_expr = plan.get("Filter")
        join_filter = plan.get("Join Filter")
        hash_condition = plan.get("Hash Cond")
        merge_condition = plan.get("Merge Cond")
        output_columns = tuple(plan.get("Output", [])) if plan.get("Output") else tuple()
        buffer_statistics = None
        if any(
            key in plan
            for key in [
                "Shared Hit",
                "Shared Hit Blocks",
                "Shared Read",
                "Shared Read Blocks",
                "Local Hit",
                "Local Hit Blocks",
                "Temp Read",
                "Temp Read Blocks",
            ]
        ):
            buffer_statistics = _extract_buffer_statistics(plan)
        return ExecutionOperator(
            operator_id=operator_id,
            operator_type=operator_type,
            startup_cost=startup_cost,
            total_cost=total_cost,
            estimated_rows=estimated_rows,
            estimated_width=estimated_width,
            actual_rows=actual_rows,
            loops=loops,
            actual_startup_time=actual_startup_time,
            actual_total_time=actual_total_time,
            relation_name=relation_name,
            schema_name=schema_name,
            alias=alias,
            index_name=index_name,
            tablespace=tablespace,
            filter_expr=filter_expr,
            index_condition=plan.get("Index Cond"),
            recheck_condition=plan.get("Recheck Cond"),
            tid_condition=plan.get("TID Cond"),
            join_filter=join_filter,
            hash_condition=hash_condition,
            merge_condition=merge_condition,
            sort_key=sort_key,
            output_columns=output_columns,
            parent_operator_id=parent_operator_id,
            peak_memory_kb=(
                int(plan["Peak Memory Usage"])
                if plan.get("Peak Memory Usage") is not None
                else None
            ),
            child_operators=tuple(
                _normalize_operator(child, f"{path}.{index}", operator_id)
                for index, child in enumerate(plan.get("Plans", []) or [])
            ),
            buffer_statistics=buffer_statistics,
            raw_properties=plan,
        )
    except Exception as exc:
        raise ParserError(
            code="PARSER_ERROR", message=f"Failed to parse execution operator: {exc}"
        ) from exc


def parse_explain_json(raw_json: Any) -> ExecutionPlan:
    if not isinstance(raw_json, (list, tuple)):
        raise ParserError(code="INVALID_PLAN", message="Expected JSON explain output as a list.")
    if not raw_json:
        raise ParserError(code="INVALID_PLAN", message="Empty explain output.")

    root_document = raw_json[0]
    if not isinstance(root_document, dict):
        raise ParserError(code="INVALID_PLAN", message="Malformed explain output root.")
    plan = root_document.get("Plan")
    if plan is None:
        raise ParserError(code="INVALID_PLAN", message="Missing Plan node.")

    execution_plan = _normalize_operator(plan)
    planning_time_ms = root_document.get("Planning Time")
    execution_time_ms = root_document.get("Execution Time")
    buffer_statistics = execution_plan.buffer_statistics
    return ExecutionPlan(
        root_operator=execution_plan,
        planning_time_ms=float(planning_time_ms) if planning_time_ms is not None else None,
        execution_time_ms=float(execution_time_ms) if execution_time_ms is not None else None,
        planning_cost=execution_plan.startup_cost,
        execution_cost=execution_plan.total_cost,
        buffer_statistics=buffer_statistics,
        wal_records=(int(plan["WAL Records"]) if plan.get("WAL Records") is not None else None),
        wal_bytes=(int(plan["WAL Bytes"]) if plan.get("WAL Bytes") is not None else None),
        planning_settings={
            str(key): str(value)
            for key, value in sorted((root_document.get("Settings") or {}).items())
        },
        raw_json={"explain": raw_json},
    )
