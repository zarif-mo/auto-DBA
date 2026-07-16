"""Rule scheduler and executor."""

import time
from dataclasses import dataclass, field

from app.core.logging import get_logger
from app.domain.entities.diagnostic_issue import DiagnosticIssue
from app.domain.rules.base import Rule, RuleConfiguration, RuleContext, RuleResult
from app.domain.rules.registry import RuleRegistry

logger = get_logger(__name__)


@dataclass
class RuleScheduler:
    """Schedules and executes rules with isolation."""

    registry: RuleRegistry
    default_config: dict[str, RuleConfiguration] = field(default_factory=dict)

    def execute(self, context: RuleContext) -> list[DiagnosticIssue]:
        """Execute all enabled rules and collect issues."""
        issues: list[DiagnosticIssue] = []
        rules = self.registry.rules_by_category()

        for rule in rules:
            config = self._get_config(rule, context)
            if not config.enabled:
                continue
            try:
                result = self._execute_rule(rule, context, config)
                if result.triggered and result.issue is not None:
                    issues.append(result.issue)
            except Exception as exc:
                logger.warning(
                    "rule_execution_failed",
                    rule_id=rule.metadata.identifier,
                    error_type=type(exc).__name__,
                )
        return issues

    def _get_config(self, rule: Rule, context: RuleContext) -> RuleConfiguration:
        if rule.metadata.identifier in context.configuration:
            return context.configuration[rule.metadata.identifier]
        if rule.metadata.identifier in self.default_config:
            return self.default_config[rule.metadata.identifier]
        return RuleConfiguration(enabled=rule.metadata.enabled_by_default)

    def _execute_rule(
        self, rule: Rule, context: RuleContext, config: RuleConfiguration
    ) -> RuleResult:
        start = time.perf_counter()
        enriched_context = RuleContext(
            query_model=context.query_model,
            execution_plan=context.execution_plan,
            metadata=context.metadata,
            configuration={rule.metadata.identifier: config, **context.configuration},
        )
        result = rule.evaluate(enriched_context)
        duration_ms = (time.perf_counter() - start) * 1000
        if result.execution_duration_ms == 0.0:
            return RuleResult(
                triggered=result.triggered,
                rule_identifier=result.rule_identifier,
                issue=result.issue,
                confidence=result.confidence,
                severity=result.severity,
                evidence=result.evidence,
                execution_duration_ms=duration_ms,
            )
        return result
