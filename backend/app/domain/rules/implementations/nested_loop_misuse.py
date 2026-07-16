"""Nested loop misuse detection rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects.confidence import Confidence
from app.domain.value_objects.priority import Priority
from app.domain.value_objects.severity import Severity


class NestedLoopMisuseRule:
    """Detects nested loop joins with large inner scans."""

    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            identifier="join.nested_loop_misuse",
            name="Nested Loop Misuse Detector",
            category=RuleCategory.JOIN,
            version="1.0.0",
            description="Detects nested loop joins where inner side is large.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        for operator in context.execution_plan.all_operators():
            if operator.operator_type != "Nested Loop":
                continue
            for child in operator.child_operators:
                rows = child.actual_rows or child.estimated_rows
                if rows > 10000:
                    return create_issue_result(
                        rule_identifier=self.metadata.identifier,
                        issue_type="Nested Loop Misuse",
                        severity=Severity.high(),
                        priority=Priority.soon(),
                        confidence=Confidence(75),
                        evidence={
                            "operator": "Nested Loop",
                            "innerOperator": child.operator_type,
                            "innerRows": rows,
                            "loops": operator.loops,
                        },
                        affected_operator="Nested Loop",
                    )
        return no_trigger(self.metadata.identifier)
