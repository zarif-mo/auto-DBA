"""Deterministic Markdown analysis report generation."""

from __future__ import annotations

from typing import Any

from app.domain.entities.analysis import Analysis


def build_markdown_report(analysis: Analysis) -> tuple[str, dict[str, Any], str]:
    """Build stable report content from a completed analysis."""
    health = analysis.health_report.to_dict() if analysis.health_report else {}
    summary = (
        f"Analysis completed with {len(analysis.issues)} finding(s) and "
        f"{len(analysis.recommendations)} recommendation(s)."
    )
    findings = {
        "issuesCount": len(analysis.issues),
        "recommendationsCount": len(analysis.recommendations),
        "healthReport": health,
        "postgresVersion": analysis.postgres_version,
        "analysisDurationMs": analysis.analysis_duration_ms,
    }
    lines = [
        "# AutoDBA Analysis Report",
        "",
        summary,
        "",
        "## Query",
        "",
        "```sql",
        analysis.sql_query.strip(),
        "```",
        "",
        "## Execution metrics",
        "",
        f"- PostgreSQL version: {analysis.postgres_version or 'Unknown'}",
        f"- Planning time: {analysis.execution_plan.planning_time_ms if analysis.execution_plan else 'Unknown'} ms",
        f"- Execution time: {analysis.execution_plan.execution_time_ms if analysis.execution_plan else 'Unknown'} ms",
        f"- Analysis duration: {analysis.analysis_duration_ms} ms",
        "",
        "## Health",
        "",
        f"- Database: {health.get('databaseHealth', 'Unknown')}/100",
        f"- Query: {health.get('queryHealth', 'Unknown')}/100",
        f"- Execution: {health.get('executionHealth', 'Unknown')}/100",
        f"- Index: {health.get('indexHealth', 'Unknown')}/100",
        f"- Statistics: {health.get('statisticsHealth', 'Unknown')}/100",
        f"- Planner: {health.get('plannerHealth', 'Unknown')}/100",
        "",
        "## Execution plan",
        "",
    ]
    if analysis.execution_plan:
        for operator in analysis.execution_plan.root_operator.breadth_first():
            relation = f" on {operator.relation_name}" if operator.relation_name else ""
            rows = (
                operator.actual_rows
                if operator.actual_rows is not None
                else operator.estimated_rows
            )
            lines.append(
                f"- {operator.operator_type}{relation}: rows {rows}, cost {operator.total_cost}"
            )
    else:
        lines.append("No execution plan is available.")
    lines.extend(["", "## Findings", ""])
    if not analysis.issues:
        lines.append("No enabled diagnostic rule produced a finding.")
    for issue in analysis.issues:
        lines.extend(
            [
                f"### {issue.issue_type}",
                "",
                f"- Severity: {issue.severity}",
                f"- Confidence: {issue.confidence.value}%",
                f"- Rule: `{issue.rule_identifier}`",
                f"- Evidence: `{issue.evidence}`",
                "",
            ]
        )
    lines.extend(["## Recommendations", ""])
    if not analysis.recommendations:
        lines.append("No recommendation was generated.")
    for recommendation in analysis.recommendations:
        lines.extend(
            [
                f"### {recommendation.title}",
                "",
                recommendation.description,
                "",
                f"- Rationale: {recommendation.rationale}",
                f"- Expected impact: {recommendation.expected_impact.value}",
                f"- Confidence: {recommendation.confidence.value}%",
                f"- Difficulty: {recommendation.implementation_difficulty.value}",
            ]
        )
        chain = recommendation.explanation_chain
        if chain:
            lines.extend(
                [
                    f"- Diagnosis: {chain.get('diagnosisSummary', 'Unknown')}",
                    f"- Supporting evidence: `{chain.get('evidence', {})}`",
                    f"- Expected improvement: {chain.get('expectedImprovement', 'Unknown')}",
                ]
            )
        if recommendation.implementation_sql:
            lines.extend(["", "```sql", recommendation.implementation_sql, "```"])
        lines.append("")
    return summary, findings, "\n".join(lines).rstrip() + "\n"
