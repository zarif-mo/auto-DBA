"""Diagnostic engine coordinating rule execution."""

from dataclasses import dataclass

from app.domain.entities.diagnostic_issue import DiagnosticIssue
from app.domain.rules.base import RuleContext
from app.domain.rules.registry import RuleRegistry
from app.domain.rules.scheduler import RuleScheduler


@dataclass
class DiagnosticEngine:
    """Coordinates detection via the rule engine."""

    registry: RuleRegistry

    def analyze(self, context: RuleContext) -> list[DiagnosticIssue]:
        """Run all diagnostic rules and return detected issues."""
        scheduler = RuleScheduler(registry=self.registry)
        return scheduler.execute(context)
