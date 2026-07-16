"""Shared helpers for rule implementations."""

import json
from datetime import UTC, datetime
from typing import Any, cast
from uuid import NAMESPACE_URL, uuid5

from app.domain.entities.diagnostic_issue import DiagnosticIssue
from app.domain.rules.base import RuleContext, RuleMetadata, RuleResult
from app.domain.value_objects.confidence import Confidence
from app.domain.value_objects.priority import Priority
from app.domain.value_objects.severity import Severity

DETERMINISTIC_DETECTED_AT = datetime(1970, 1, 1, tzinfo=UTC)


def get_threshold(context: RuleContext, key: str, default: float | int) -> float | int:
    """Read threshold from rule configuration."""
    for config in context.configuration.values():
        if key in config.thresholds:
            return cast(float | int, config.thresholds[key])
    return default


def build_issue(
    rule: RuleMetadata,
    issue_type: str,
    severity: Severity,
    priority: Priority,
    confidence: Confidence,
    evidence: dict[str, Any],
    affected_operator: str | None = None,
    affected_table: str | None = None,
    affected_index: str | None = None,
) -> DiagnosticIssue:
    return DiagnosticIssue(
        issue_id=uuid5(
            NAMESPACE_URL,
            f"autodba:issue:{rule.identifier}:{json.dumps(evidence, sort_keys=True, default=str)}",
        ),
        issue_type=issue_type,
        severity=severity,
        priority=priority,
        confidence=confidence,
        rule_identifier=rule.identifier,
        evidence=evidence,
        affected_operator=affected_operator,
        affected_table=affected_table,
        affected_index=affected_index,
        detected_at=DETERMINISTIC_DETECTED_AT,
    )


def not_triggered(rule_id: str) -> RuleResult:
    return RuleResult(triggered=False, rule_identifier=rule_id)


def triggered_result(issue: DiagnosticIssue, evidence: dict[str, Any]) -> RuleResult:
    return RuleResult(
        triggered=True,
        rule_identifier=issue.rule_identifier,
        issue=issue,
        confidence=issue.confidence,
        severity=issue.severity,
        evidence=evidence,
    )


def create_issue_result(
    rule_identifier: str,
    issue_type: str,
    severity: Severity,
    priority: Priority,
    confidence: Confidence,
    evidence: dict[str, Any],
    affected_operator: str | None = None,
    affected_table: str | None = None,
    affected_index: str | None = None,
) -> RuleResult:
    """Create a triggered rule result with an issue."""
    issue = DiagnosticIssue(
        issue_id=uuid5(
            NAMESPACE_URL,
            f"autodba:issue:{rule_identifier}:{json.dumps(evidence, sort_keys=True, default=str)}",
        ),
        issue_type=issue_type,
        severity=severity,
        priority=priority,
        confidence=confidence,
        rule_identifier=rule_identifier,
        evidence=evidence,
        affected_operator=affected_operator,
        affected_table=affected_table,
        affected_index=affected_index,
        detected_at=DETERMINISTIC_DETECTED_AT,
    )
    return RuleResult(
        triggered=True,
        rule_identifier=rule_identifier,
        issue=issue,
        confidence=confidence,
        severity=severity,
        evidence=evidence,
    )


def no_trigger(rule_identifier: str) -> RuleResult:
    """Return a non-triggered result."""
    return RuleResult(triggered=False, rule_identifier=rule_identifier)
