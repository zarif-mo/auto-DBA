"""Expensive GROUP BY rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects import Confidence, Priority, Severity


class ExpensiveGroupByRule:
    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            "aggregate.expensive_group_by",
            "Expensive GROUP BY Detector",
            RuleCategory.AGGREGATE,
            "1.0.0",
            "Detects high-cost grouped aggregate operations.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        for op in context.execution_plan.all_operators():
            group_key = op.raw_properties.get("Group Key")
            if "Aggregate" in op.operator_type and group_key and op.total_cost >= 100000:
                return create_issue_result(
                    self.metadata.identifier,
                    "Expensive GROUP BY",
                    Severity.medium(),
                    Priority.planned(),
                    Confidence(80),
                    {"groupKey": group_key, "cost": op.total_cost},
                    affected_operator=op.operator_type,
                )
        return no_trigger(self.metadata.identifier)
