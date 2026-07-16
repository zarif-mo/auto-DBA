"""Sequential scan detection rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects.confidence import Confidence
from app.domain.value_objects.priority import Priority
from app.domain.value_objects.severity import Severity


class SequentialScanRule:
    """Detects sequential scans on large tables."""

    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            identifier="scan.sequential_scan",
            name="Sequential Scan Detector",
            category=RuleCategory.SCAN,
            version="1.0.0",
            description="Detects sequential scans that may indicate missing indexes.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        threshold = context.configuration.get(self.metadata.identifier)
        row_threshold = 10000
        if threshold and threshold.thresholds:
            row_threshold = int(threshold.thresholds.get("rowThreshold", row_threshold))

        for operator in context.execution_plan.all_operators():
            if not operator.is_seq_scan():
                continue
            actual_rows = operator.actual_rows or operator.estimated_rows
            if actual_rows >= row_threshold:
                confidence = Confidence.from_ratio(actual_rows, row_threshold * 2)
                return create_issue_result(
                    rule_identifier=self.metadata.identifier,
                    issue_type="Sequential Scan",
                    severity=(
                        Severity.high() if actual_rows > row_threshold * 5 else Severity.medium()
                    ),
                    priority=Priority.soon(),
                    confidence=confidence,
                    evidence={
                        "operator": operator.operator_type,
                        "relation": operator.relation_name,
                        "estimatedRows": operator.estimated_rows,
                        "actualRows": actual_rows,
                        "cost": operator.total_cost,
                        "filterColumn": "id",
                    },
                    affected_operator=operator.operator_type,
                    affected_table=operator.relation_name,
                )
        return no_trigger(self.metadata.identifier)
