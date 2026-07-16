"""Expensive hash join rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects import Confidence, Priority, Severity


class ExpensiveHashJoinRule:
    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            "join.expensive_hash_join",
            "Expensive Hash Join Detector",
            RuleCategory.JOIN,
            "1.0.0",
            "Detects costly or multi-batch hash joins.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        for op in context.execution_plan.all_operators():
            if op.operator_type == "Hash Join" and (
                op.total_cost >= 100000 or int(op.raw_properties.get("Hash Batches", 1) or 1) > 1
            ):
                return create_issue_result(
                    self.metadata.identifier,
                    "Expensive Hash Join",
                    Severity.high(),
                    Priority.soon(),
                    Confidence(85),
                    {"cost": op.total_cost, "batches": op.raw_properties.get("Hash Batches", 1)},
                    affected_operator=op.operator_type,
                )
        return no_trigger(self.metadata.identifier)
