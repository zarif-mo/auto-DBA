"""Disk sort detection rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects.confidence import Confidence
from app.domain.value_objects.priority import Priority
from app.domain.value_objects.severity import Severity


class DiskSortRule:
    """Detects sort operations that spilled to disk."""

    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            identifier="sort.disk_sort",
            name="Disk Sort Detector",
            category=RuleCategory.SORT,
            version="1.0.0",
            description="Detects external merge sorts indicating work_mem exhaustion.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        for operator in context.execution_plan.all_operators():
            if not operator.is_sort():
                continue
            props = operator.raw_properties
            sort_method = props.get("Sort Method", "")
            if "external" in sort_method.lower() or "disk" in sort_method.lower():
                return create_issue_result(
                    rule_identifier=self.metadata.identifier,
                    issue_type="Disk Sort",
                    severity=Severity.medium(),
                    priority=Priority.soon(),
                    confidence=Confidence(90),
                    evidence={
                        "operator": operator.operator_type,
                        "sortMethod": sort_method,
                        "actualRows": operator.actual_rows or operator.estimated_rows,
                    },
                    affected_operator=operator.operator_type,
                )
            if operator.buffer_statistics and operator.buffer_statistics.temp_written > 0:
                return create_issue_result(
                    rule_identifier=self.metadata.identifier,
                    issue_type="Disk Sort",
                    severity=Severity.medium(),
                    priority=Priority.soon(),
                    confidence=Confidence(80),
                    evidence={
                        "operator": operator.operator_type,
                        "tempWritten": operator.buffer_statistics.temp_written,
                    },
                    affected_operator=operator.operator_type,
                )
        return no_trigger(self.metadata.identifier)
