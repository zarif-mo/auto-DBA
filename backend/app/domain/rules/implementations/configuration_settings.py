"""Configuration diagnostic rules."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects import Confidence, Priority, Severity


def _memory_kb(value: str) -> int:
    normalized = value.strip().lower()
    multipliers = {"kb": 1, "mb": 1024, "gb": 1024 * 1024}
    for suffix, multiplier in multipliers.items():
        if normalized.endswith(suffix):
            return int(float(normalized[: -len(suffix)]) * multiplier)
    return int(float(normalized))


class LowWorkMemRule:
    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            "configuration.low_work_mem",
            "Low work_mem Detector",
            RuleCategory.CONFIGURATION,
            "1.0.0",
            "Detects disk-intensive plans combined with a small work_mem setting.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        value = context.metadata.settings.get("work_mem")
        disk_operation = any(
            op.buffer_statistics and op.buffer_statistics.temp_written > 0
            for op in context.execution_plan.all_operators()
        )
        if value and disk_operation and _memory_kb(value) < 8192:
            return create_issue_result(
                self.metadata.identifier,
                "Low work_mem",
                Severity.medium(),
                Priority.soon(),
                Confidence(85),
                {"workMem": value, "temporaryWritesDetected": True},
            )
        return no_trigger(self.metadata.identifier)


class DisabledParallelismRule:
    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            "configuration.disabled_parallelism",
            "Disabled Parallelism Detector",
            RuleCategory.CONFIGURATION,
            "1.0.0",
            "Detects large scans while per-query parallel workers are disabled.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        setting = context.metadata.settings.get("max_parallel_workers_per_gather")
        large_scan = next(
            (
                op
                for op in context.execution_plan.all_operators()
                if op.is_seq_scan() and (op.actual_rows or op.estimated_rows) >= 100000
            ),
            None,
        )
        if setting == "0" and large_scan is not None:
            return create_issue_result(
                self.metadata.identifier,
                "Disabled Parallelism",
                Severity.low(),
                Priority.planned(),
                Confidence(75),
                {"maxParallelWorkersPerGather": setting, "relation": large_scan.relation_name},
                affected_operator=large_scan.operator_type,
                affected_table=large_scan.relation_name,
            )
        return no_trigger(self.metadata.identifier)
