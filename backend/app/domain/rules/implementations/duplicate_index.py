"""Duplicate index rule."""

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects import Confidence, Priority, Severity


class DuplicateIndexRule:
    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            "index.duplicate_index",
            "Duplicate Index Detector",
            RuleCategory.INDEX,
            "1.0.0",
            "Detects identical index definitions on one table.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        for table in sorted(context.metadata.indexes):
            seen: dict[str, str] = {}
            for index in context.metadata.indexes[table]:
                definition = str(index.get("definition", "")).lower().split(" using ", 1)[-1]
                if definition and definition in seen:
                    return create_issue_result(
                        self.metadata.identifier,
                        "Duplicate Index",
                        Severity.low(),
                        Priority.planned(),
                        Confidence(95),
                        {"relation": table, "indexes": [seen[definition], index.get("name")]},
                        affected_table=table,
                        affected_index=str(index.get("name")),
                    )
                seen[definition] = str(index.get("name", ""))
        return no_trigger(self.metadata.identifier)
