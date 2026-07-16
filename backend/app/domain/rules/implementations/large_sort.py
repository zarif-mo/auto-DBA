"""Large sort rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects import Confidence, Priority, Severity


class LargeSortRule:
    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            "sort.large_sort",
            "Large Sort Detector",
            RuleCategory.SORT,
            "1.0.0",
            "Detects sorts processing large row sets.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        for op in context.execution_plan.all_operators():
            rows = op.actual_rows or op.estimated_rows
            if op.is_sort() and rows >= 100000:
                return create_issue_result(
                    self.metadata.identifier,
                    "Large Sort",
                    Severity.medium(),
                    Priority.planned(),
                    Confidence(80),
                    {"rows": rows, "sortKey": op.sort_key},
                    affected_operator=op.operator_type,
                )
        return no_trigger(self.metadata.identifier)
