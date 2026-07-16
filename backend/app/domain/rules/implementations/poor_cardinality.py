"""Poor cardinality estimate rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects import Confidence, Priority, Severity


class PoorCardinalityEstimateRule:
    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            "statistics.poor_cardinality_estimate",
            "Poor Cardinality Estimate Detector",
            RuleCategory.STATISTICS,
            "1.0.0",
            "Detects row estimates differing by at least one order of magnitude.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        for op in context.execution_plan.all_operators():
            if op.actual_rows is None or op.estimated_rows <= 0:
                continue
            ratio = max(
                op.actual_rows / op.estimated_rows, op.estimated_rows / max(op.actual_rows, 1)
            )
            if ratio >= 10:
                return create_issue_result(
                    self.metadata.identifier,
                    "Poor Cardinality Estimate",
                    Severity.medium(),
                    Priority.soon(),
                    Confidence(85),
                    {
                        "operator": op.operator_type,
                        "estimatedRows": op.estimated_rows,
                        "actualRows": op.actual_rows,
                        "ratio": round(ratio, 2),
                    },
                    affected_operator=op.operator_type,
                    affected_table=op.relation_name,
                )
        return no_trigger(self.metadata.identifier)
