"""Cartesian join detection rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects.confidence import Confidence
from app.domain.value_objects.priority import Priority
from app.domain.value_objects.severity import Severity


class CartesianJoinRule:
    """Detects nested loops without join filter (Cartesian product)."""

    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            identifier="join.cartesian_join",
            name="Cartesian Join Detector",
            category=RuleCategory.JOIN,
            version="1.0.0",
            description="Detects joins without proper join conditions.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        for operator in context.execution_plan.all_operators():
            if operator.operator_type != "Nested Loop":
                continue
            if (
                not operator.join_filter
                and not operator.merge_condition
                and not operator.hash_condition
            ):
                if len(operator.child_operators) >= 2:
                    left_rows = (
                        operator.child_operators[0].actual_rows
                        or operator.child_operators[0].estimated_rows
                    )
                    right_rows = (
                        operator.child_operators[1].actual_rows
                        or operator.child_operators[1].estimated_rows
                    )
                    if left_rows > 100 and right_rows > 100:
                        return create_issue_result(
                            rule_identifier=self.metadata.identifier,
                            issue_type="Cartesian Join",
                            severity=Severity.critical(),
                            priority=Priority.immediate(),
                            confidence=Confidence(95),
                            evidence={
                                "operator": "Nested Loop",
                                "leftRows": left_rows,
                                "rightRows": right_rows,
                            },
                            affected_operator="Nested Loop",
                        )
        return no_trigger(self.metadata.identifier)
