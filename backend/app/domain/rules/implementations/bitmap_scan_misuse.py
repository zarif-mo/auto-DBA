"""Bitmap scan misuse rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects import Confidence, Priority, Severity


class BitmapScanMisuseRule:
    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            "scan.bitmap_scan_misuse",
            "Bitmap Scan Misuse Detector",
            RuleCategory.SCAN,
            "1.0.0",
            "Detects lossy or highly rechecked bitmap heap scans.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        for op in context.execution_plan.all_operators():
            if op.operator_type == "Bitmap Heap Scan":
                removed = float(op.raw_properties.get("Rows Removed by Index Recheck", 0) or 0)
                rows = op.actual_rows or op.estimated_rows
                if removed >= max(1000, rows):
                    return create_issue_result(
                        self.metadata.identifier,
                        "Bitmap Scan Misuse",
                        Severity.medium(),
                        Priority.planned(),
                        Confidence(80),
                        {
                            "relation": op.relation_name,
                            "rowsRemovedByRecheck": removed,
                            "actualRows": rows,
                        },
                        op.operator_type,
                        op.relation_name,
                    )
        return no_trigger(self.metadata.identifier)
