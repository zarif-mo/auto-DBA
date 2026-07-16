"""Planner cost versus observed runtime rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects import Confidence, Priority, Severity


class MisleadingCostRule:
    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            "planner.misleading_cost",
            "Misleading Cost Estimation Detector",
            RuleCategory.PLANNER,
            "1.0.0",
            "Detects operators whose cost ranking materially disagrees with observed runtime.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        operators = [
            op
            for op in context.execution_plan.all_operators()
            if op.actual_total_time is not None and op.actual_total_time > 0
        ]
        if len(operators) < 2:
            return no_trigger(self.metadata.identifier)
        highest_cost = max(operators, key=lambda op: (op.total_cost, op.operator_type))
        slowest = max(operators, key=lambda op: (op.actual_total_time or 0, op.operator_type))
        if highest_cost.operator_id != slowest.operator_id and (
            (slowest.actual_total_time or 0) >= 2 * (highest_cost.actual_total_time or 1)
        ):
            return create_issue_result(
                self.metadata.identifier,
                "Misleading Cost Estimation",
                Severity.medium(),
                Priority.planned(),
                Confidence(75),
                {
                    "highestCostOperator": highest_cost.operator_type,
                    "highestCost": highest_cost.total_cost,
                    "slowestOperator": slowest.operator_type,
                    "slowestTimeMs": slowest.actual_total_time,
                },
                affected_operator=slowest.operator_type,
                affected_table=slowest.relation_name,
            )
        return no_trigger(self.metadata.identifier)
