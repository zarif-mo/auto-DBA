"""Unused index rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects import Confidence, Priority, Severity


class UnusedIndexRule:
    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            "index.unused_index",
            "Unused Index Detector",
            RuleCategory.INDEX,
            "1.0.0",
            "Detects non-unique indexes with no recorded scans.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        for table in sorted(context.metadata.indexes):
            for index in context.metadata.indexes[table]:
                if not index.get("unique") and int(index.get("scans", 0)) == 0:
                    return create_issue_result(
                        self.metadata.identifier,
                        "Unused Index",
                        Severity.low(),
                        Priority.optional(),
                        Confidence(65),
                        {"relation": table, "index": index.get("name"), "scans": 0},
                        affected_table=table,
                        affected_index=str(index.get("name")),
                    )
        return no_trigger(self.metadata.identifier)
