"""Missing index detection rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects.confidence import Confidence
from app.domain.value_objects.priority import Priority
from app.domain.value_objects.severity import Severity


class MissingIndexRule:
    """Detects tables scanned without index usage."""

    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            identifier="index.missing_index",
            name="Missing Index Detector",
            category=RuleCategory.INDEX,
            version="1.0.0",
            description="Detects large sequential scans where no suitable index exists.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        tables_with_index_scan: set[str] = set()
        for operator in context.execution_plan.all_operators():
            if operator.is_index_scan() and operator.relation_name:
                tables_with_index_scan.add(operator.relation_name)

        for operator in context.execution_plan.all_operators():
            if not operator.is_seq_scan() or not operator.relation_name:
                continue
            table = operator.relation_name
            if table in tables_with_index_scan:
                continue
            actual_rows = operator.actual_rows or operator.estimated_rows
            if actual_rows < 1000:
                continue
            table_indexes = context.metadata.indexes.get(table, [])
            if not table_indexes:
                return create_issue_result(
                    rule_identifier=self.metadata.identifier,
                    issue_type="Missing Index",
                    severity=Severity.high(),
                    priority=Priority.immediate(),
                    confidence=Confidence(85),
                    evidence={
                        "relation": table,
                        "actualRows": actual_rows,
                        "column": "id",
                        "rationale": f"No indexes found for table {table} during sequential scan.",
                    },
                    affected_table=table,
                )
        return no_trigger(self.metadata.identifier)
