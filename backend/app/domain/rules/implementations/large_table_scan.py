"""Large table scan detection rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects.confidence import Confidence
from app.domain.value_objects.priority import Priority
from app.domain.value_objects.severity import Severity


class LargeTableScanRule:
    """Detects scans on very large tables."""

    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            identifier="scan.large_table_scan",
            name="Large Table Scan Detector",
            category=RuleCategory.SCAN,
            version="1.0.0",
            description="Detects scans on tables exceeding size threshold.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        size_threshold = 1_000_000
        for operator in context.execution_plan.all_operators():
            if operator.operator_type not in ("Seq Scan", "Parallel Seq Scan"):
                continue
            if not operator.relation_name:
                continue
            table_info = context.metadata.tables.get(operator.relation_name, {})
            row_count = table_info.get("estimated_rows", 0)
            actual_rows = operator.actual_rows or operator.estimated_rows
            effective_rows = max(row_count, actual_rows)
            if effective_rows >= size_threshold:
                return create_issue_result(
                    rule_identifier=self.metadata.identifier,
                    issue_type="Large Table Scan",
                    severity=Severity.high(),
                    priority=Priority.soon(),
                    confidence=Confidence(80),
                    evidence={
                        "relation": operator.relation_name,
                        "rowCount": effective_rows,
                        "operator": operator.operator_type,
                    },
                    affected_table=operator.relation_name,
                )
        return no_trigger(self.metadata.identifier)
