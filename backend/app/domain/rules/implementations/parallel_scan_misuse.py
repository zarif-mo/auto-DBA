"""Parallel sequential scan misuse rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects import Confidence, Priority, Severity


class ParallelScanMisuseRule:
    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            "scan.parallel_scan_misuse",
            "Parallel Sequential Scan Misuse Detector",
            RuleCategory.SCAN,
            "1.0.0",
            "Detects parallel scans whose setup overhead outweighs a small row set.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        for op in context.execution_plan.all_operators():
            rows = op.actual_rows if op.actual_rows is not None else op.estimated_rows
            if op.operator_type == "Parallel Seq Scan" and rows < 1000:
                return create_issue_result(
                    self.metadata.identifier,
                    "Parallel Sequential Scan Misuse",
                    Severity.low(),
                    Priority.planned(),
                    Confidence(70),
                    {"relation": op.relation_name, "rows": rows},
                    affected_operator=op.operator_type,
                    affected_table=op.relation_name,
                )
        return no_trigger(self.metadata.identifier)
