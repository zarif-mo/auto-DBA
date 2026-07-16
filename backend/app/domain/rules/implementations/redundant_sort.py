"""Redundant nested sort rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects import Confidence, Priority, Severity


class RedundantSortRule:
    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            "sort.redundant_sort",
            "Redundant Sort Detector",
            RuleCategory.SORT,
            "1.0.0",
            "Detects adjacent sorts on identical keys.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        for op in context.execution_plan.all_operators():
            if op.is_sort() and len(op.child_operators) == 1:
                child = op.child_operators[0]
                if child.is_sort() and child.sort_key == op.sort_key:
                    return create_issue_result(
                        self.metadata.identifier,
                        "Redundant Sort",
                        Severity.low(),
                        Priority.planned(),
                        Confidence(90),
                        {"sortKey": op.sort_key},
                        affected_operator=op.operator_type,
                    )
        return no_trigger(self.metadata.identifier)
