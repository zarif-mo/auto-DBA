"""Outdated statistics detection rule."""

from datetime import datetime

from app.domain.rules.base import RuleCategory, RuleContext, RuleMetadata, RuleResult
from app.domain.rules.implementations._helpers import create_issue_result, no_trigger
from app.domain.value_objects.confidence import Confidence
from app.domain.value_objects.priority import Priority
from app.domain.value_objects.severity import Severity


class OutdatedStatisticsRule:
    """Detects tables with potentially outdated statistics."""

    @property
    def metadata(self) -> RuleMetadata:
        return RuleMetadata(
            identifier="statistics.outdated",
            name="Outdated Statistics Detector",
            category=RuleCategory.STATISTICS,
            version="1.0.0",
            description="Detects tables where last analyze is stale.",
        )

    def evaluate(self, context: RuleContext) -> RuleResult:
        configuration = context.configuration.get(self.metadata.identifier)
        stale_days = float(configuration.thresholds.get("staleDays", 7)) if configuration else 7.0
        for table_name in sorted(context.metadata.statistics):
            stats = context.metadata.statistics[table_name]
            last_analyze = stats.get("last_analyze")
            age_days = stats.get("analyze_age_days")
            if last_analyze is None or (age_days is not None and float(age_days) >= stale_days):
                return create_issue_result(
                    rule_identifier=self.metadata.identifier,
                    issue_type="Outdated Statistics",
                    severity=Severity.medium(),
                    priority=Priority.planned(),
                    confidence=Confidence(70),
                    evidence={
                        "relation": table_name,
                        "lastAnalyze": (
                            last_analyze.isoformat()
                            if isinstance(last_analyze, datetime)
                            else last_analyze
                        ),
                        "ageDays": age_days,
                        "thresholdDays": stale_days,
                        "rationale": "Statistics are missing or older than the configured threshold.",
                    },
                    affected_table=table_name,
                )
        return no_trigger(self.metadata.identifier)
