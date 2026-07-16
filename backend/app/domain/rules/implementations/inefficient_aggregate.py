"""Aggregate efficiency rules."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects import Confidence, Priority, Severity


class InefficientAggregateRule:
    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            "aggregate.inefficient_aggregate",
            "Inefficient Aggregate Detector",
            RuleCategory.AGGREGATE,
            "1.0.0",
            "Detects aggregates consuming a very large input row set.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        for op in context.execution_plan.all_operators():
            if "Aggregate" not in op.operator_type or not op.child_operators:
                continue
            child = op.child_operators[0]
            input_rows = (
                child.actual_rows if child.actual_rows is not None else child.estimated_rows
            )
            if input_rows >= 100000:
                return create_issue_result(
                    self.metadata.identifier,
                    "Inefficient Aggregate",
                    Severity.medium(),
                    Priority.planned(),
                    Confidence(78),
                    {"inputRows": input_rows, "strategy": op.raw_properties.get("Strategy")},
                    affected_operator=op.operator_type,
                )
        return no_trigger(self.metadata.identifier)
