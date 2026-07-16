"""Planner estimate mismatch detection rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects.confidence import Confidence
from app.domain.value_objects.priority import Priority
from app.domain.value_objects.severity import Severity


class EstimateMismatchRule:
    """Detects large discrepancies between estimated and actual rows."""

    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            identifier="planner.estimate_mismatch",
            name="Estimate Mismatch Detector",
            category=RuleCategory.PLANNER,
            version="1.0.0",
            description="Detects planner row estimate mismatches exceeding threshold.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        if not context.execution_plan.has_analyze_data():
            return no_trigger(self.metadata.identifier)

        mismatch_ratio = 10.0
        config = context.configuration.get(self.metadata.identifier)
        if config and config.thresholds:
            mismatch_ratio = float(config.thresholds.get("mismatchRatio", mismatch_ratio))

        worst_ratio = 0.0
        worst_op = None
        for operator in context.execution_plan.all_operators():
            if operator.actual_rows is None or operator.estimated_rows <= 0:
                continue
            ratio = max(
                operator.actual_rows / operator.estimated_rows,
                operator.estimated_rows / max(operator.actual_rows, 1),
            )
            if ratio > worst_ratio:
                worst_ratio = ratio
                worst_op = operator

        if worst_op and worst_ratio >= mismatch_ratio:
            return create_issue_result(
                rule_identifier=self.metadata.identifier,
                issue_type="Estimate Mismatch",
                severity=Severity.high() if worst_ratio > 100 else Severity.medium(),
                priority=Priority.soon(),
                confidence=Confidence.from_ratio(worst_ratio, mismatch_ratio * 10),
                evidence={
                    "operator": worst_op.operator_type,
                    "relation": worst_op.relation_name,
                    "estimatedRows": worst_op.estimated_rows,
                    "actualRows": worst_op.actual_rows,
                    "mismatchRatio": round(worst_ratio, 2),
                },
                affected_operator=worst_op.operator_type,
                affected_table=worst_op.relation_name,
            )
        return no_trigger(self.metadata.identifier)
