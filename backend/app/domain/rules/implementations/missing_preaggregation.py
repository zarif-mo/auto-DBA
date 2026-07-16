"""Missing pre-aggregation opportunity rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects import Confidence, Priority, Severity


class MissingPreaggregationRule:
    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            "aggregate.missing_preaggregation",
            "Missing Pre-aggregation Detector",
            RuleCategory.AGGREGATE,
            "1.0.0",
            "Detects joins processing large inputs before a parent aggregate.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        for op in context.execution_plan.all_operators():
            if "Aggregate" not in op.operator_type or not op.child_operators:
                continue
            child = op.child_operators[0]
            rows = child.actual_rows if child.actual_rows is not None else child.estimated_rows
            if child.is_join() and rows >= 100000:
                return create_issue_result(
                    self.metadata.identifier,
                    "Missing Pre-aggregation Opportunity",
                    Severity.medium(),
                    Priority.planned(),
                    Confidence(65),
                    {"joinOperator": child.operator_type, "rowsBeforeAggregate": rows},
                    affected_operator=child.operator_type,
                )
        return no_trigger(self.metadata.identifier)
