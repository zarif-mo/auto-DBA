"""Recommendation engine."""

import re
from dataclasses import dataclass, replace
from uuid import NAMESPACE_URL, UUID, uuid5

from app.domain.entities.diagnostic_issue import DiagnosticIssue
from app.domain.entities.execution_plan import ExecutionPlan
from app.domain.entities.query_model import QueryModel
from app.domain.entities.recommendation import (
    ExpectedImpact,
    ImplementationDifficulty,
    Recommendation,
    RecommendationCategory,
)
from app.domain.services.diagnosis_engine import DiagnosisEngine
from app.domain.services.explanation_engine import ExplanationEngine
from app.domain.value_objects.confidence import Confidence


@dataclass
class RecommendationEngine:
    """Generates optimization recommendations from diagnostic issues."""

    def generate(
        self,
        issues: list[DiagnosticIssue],
        query_model: QueryModel,
        execution_plan: ExecutionPlan,
    ) -> list[Recommendation]:
        """Map issues to actionable recommendations."""
        recommendations: list[Recommendation] = []
        for issue in issues:
            recs = self._map_issue(issue, query_model)
            recommendations.extend(recs)
        unique = self._deduplicate(recommendations)
        issue_by_id = {issue.issue_id: issue for issue in issues}
        diagnosis_by_issue = {
            diagnosis.issue_id: diagnosis for diagnosis in DiagnosisEngine().diagnose(issues)
        }
        explained: list[Recommendation] = []
        for recommendation in unique:
            if not recommendation.related_issue_ids:
                explained.append(recommendation)
                continue
            issue = issue_by_id[recommendation.related_issue_ids[0]]
            diagnosis = diagnosis_by_issue[issue.issue_id]
            explained.append(
                replace(
                    recommendation,
                    explanation_chain=ExplanationEngine().explain(issue, diagnosis, recommendation),
                )
            )
        return explained

    def _map_issue(self, issue: DiagnosticIssue, query_model: QueryModel) -> list[Recommendation]:
        issue_type = issue.issue_type.lower()
        table = issue.affected_table or (
            query_model.referenced_tables[0] if query_model.referenced_tables else "unknown_table"
        )

        if "sequential scan" in issue_type or issue.rule_identifier == "scan.sequential_scan":
            return [
                self._create_index_recommendation(issue, table),
            ]
        if "missing index" in issue_type or issue.rule_identifier == "index.missing_index":
            column = issue.evidence.get("column", "id")
            table_sql = self._quote_identifier(table)
            column_sql = self._quote_identifier(str(column))
            index_sql = self._quote_identifier(f"idx_{self._slug(table)}_{self._slug(str(column))}")
            return [
                Recommendation(
                    recommendation_id=self._id(issue, f"create-index:{table}:{column}"),
                    title=f"Create index on {table}({column})",
                    description=f"A sequential scan was detected on {table}. Creating an index may improve performance.",
                    category=RecommendationCategory.INDEX,
                    confidence=issue.confidence,
                    expected_impact=ExpectedImpact.HIGH,
                    implementation_difficulty=ImplementationDifficulty.EASY,
                    rationale=issue.evidence.get("rationale", issue.issue_type),
                    related_issue_ids=(issue.issue_id,),
                    implementation_sql=(
                        "-- Advisory only: review on a staging system first.\n"
                        f"CREATE INDEX CONCURRENTLY {index_sql} ON {table_sql} ({column_sql});"
                    ),
                )
            ]
        if "nested loop" in issue_type or issue.rule_identifier == "join.nested_loop_misuse":
            return [
                Recommendation(
                    recommendation_id=self._id(issue, "review-join-strategy"),
                    title="Review join strategy",
                    description="Nested loop join may be inefficient for large row sets. Consider hash join or adding indexes.",
                    category=RecommendationCategory.QUERY_REWRITE,
                    confidence=issue.confidence,
                    expected_impact=ExpectedImpact.MEDIUM,
                    implementation_difficulty=ImplementationDifficulty.MODERATE,
                    rationale=str(issue.evidence),
                    related_issue_ids=(issue.issue_id,),
                )
            ]
        if "disk sort" in issue_type or issue.rule_identifier == "sort.disk_sort":
            return [
                Recommendation(
                    recommendation_id=self._id(issue, "optimize-disk-sort"),
                    title="Increase work_mem or optimize sort",
                    description="Sort operation spilled to disk. Increase work_mem or reduce sorted data volume.",
                    category=RecommendationCategory.CONFIGURATION,
                    confidence=issue.confidence,
                    expected_impact=ExpectedImpact.MEDIUM,
                    implementation_difficulty=ImplementationDifficulty.EASY,
                    rationale=str(issue.evidence),
                    related_issue_ids=(issue.issue_id,),
                    implementation_sql="-- Session-level Advisory example only.\nSET work_mem = '256MB';",
                )
            ]
        if "outdated statistics" in issue_type or issue.rule_identifier == "statistics.outdated":
            return [
                Recommendation(
                    recommendation_id=self._id(issue, f"analyze:{table}"),
                    title=f"Run ANALYZE on {table}",
                    description="Table statistics appear outdated, which can cause poor planner decisions.",
                    category=RecommendationCategory.STATISTICS,
                    confidence=issue.confidence,
                    expected_impact=ExpectedImpact.HIGH,
                    implementation_difficulty=ImplementationDifficulty.EASY,
                    rationale=str(issue.evidence),
                    related_issue_ids=(issue.issue_id,),
                    implementation_sql=f"-- Advisory only; execute manually after review.\nANALYZE {self._quote_identifier(table)};",
                )
            ]
        if (
            "estimate mismatch" in issue_type
            or issue.rule_identifier == "planner.estimate_mismatch"
        ):
            return [
                Recommendation(
                    recommendation_id=self._id(issue, f"refresh-statistics:{table}"),
                    title="Refresh statistics and review query",
                    description="Large discrepancy between estimated and actual row counts detected.",
                    category=RecommendationCategory.STATISTICS,
                    confidence=issue.confidence,
                    expected_impact=ExpectedImpact.HIGH,
                    implementation_difficulty=ImplementationDifficulty.MODERATE,
                    rationale=str(issue.evidence),
                    related_issue_ids=(issue.issue_id,),
                    implementation_sql=f"-- Advisory only; execute manually after review.\nANALYZE {self._quote_identifier(table)};",
                )
            ]
        if "cartesian" in issue_type:
            return [
                Recommendation(
                    recommendation_id=self._id(issue, "fix-cartesian-join"),
                    title="Fix Cartesian join",
                    description="A Cartesian product was detected. Add proper join conditions.",
                    category=RecommendationCategory.QUERY_REWRITE,
                    confidence=issue.confidence,
                    expected_impact=ExpectedImpact.VERY_HIGH,
                    implementation_difficulty=ImplementationDifficulty.MODERATE,
                    rationale=str(issue.evidence),
                    related_issue_ids=(issue.issue_id,),
                )
            ]
        if "duplicate index" in issue_type:
            return [
                Recommendation(
                    recommendation_id=self._id(issue, "remove-duplicate-index"),
                    title="Remove duplicate index",
                    description="Duplicate indexes increase maintenance overhead without benefit.",
                    category=RecommendationCategory.INDEX,
                    confidence=issue.confidence,
                    expected_impact=ExpectedImpact.LOW,
                    implementation_difficulty=ImplementationDifficulty.EASY,
                    rationale=str(issue.evidence),
                    related_issue_ids=(issue.issue_id,),
                )
            ]
        if "unused index" in issue_type:
            idx = issue.affected_index or "index_name"
            return [
                Recommendation(
                    recommendation_id=self._id(issue, f"review-unused-index:{idx}"),
                    title=f"Consider dropping unused index {idx}",
                    description="Index has zero scans and may be unnecessary.",
                    category=RecommendationCategory.INDEX,
                    confidence=issue.confidence,
                    expected_impact=ExpectedImpact.LOW,
                    implementation_difficulty=ImplementationDifficulty.EASY,
                    rationale=str(issue.evidence),
                    related_issue_ids=(issue.issue_id,),
                    implementation_sql=(
                        "-- DESTRUCTIVE ADVISORY: verify dependencies and backups before manual execution.\n"
                        f"DROP INDEX CONCURRENTLY IF EXISTS {self._quote_identifier(idx)};"
                    ),
                )
            ]

        return [
            Recommendation(
                recommendation_id=self._id(issue, f"review:{issue.issue_type}"),
                title=f"Review: {issue.issue_type}",
                description=f"Performance issue detected: {issue.issue_type}",
                category=RecommendationCategory.QUERY_REWRITE,
                confidence=Confidence(issue.confidence.value),
                expected_impact=ExpectedImpact.UNKNOWN,
                implementation_difficulty=ImplementationDifficulty.MODERATE,
                rationale=str(issue.evidence),
                related_issue_ids=(issue.issue_id,),
            )
        ]

    def _create_index_recommendation(self, issue: DiagnosticIssue, table: str) -> Recommendation:
        filter_col = issue.evidence.get("filterColumn", "id")
        table_sql = self._quote_identifier(table)
        column_sql = self._quote_identifier(str(filter_col))
        index_sql = self._quote_identifier(f"idx_{self._slug(table)}_scan")
        return Recommendation(
            recommendation_id=self._id(issue, f"create-index:{table}:{filter_col}"),
            title=f"Create index on {table}",
            description=f"Sequential scan on {table} with {issue.evidence.get('actualRows', 'many')} rows.",
            category=RecommendationCategory.INDEX,
            confidence=issue.confidence,
            expected_impact=ExpectedImpact.HIGH,
            implementation_difficulty=ImplementationDifficulty.EASY,
            rationale="Sequential scan on large table without usable index.",
            related_issue_ids=(issue.issue_id,),
            implementation_sql=(
                "-- Advisory only: review on a staging system first.\n"
                f"CREATE INDEX CONCURRENTLY {index_sql} ON {table_sql} ({column_sql});"
            ),
        )

    def _deduplicate(self, recommendations: list[Recommendation]) -> list[Recommendation]:
        seen: set[str] = set()
        unique: list[Recommendation] = []
        for rec in sorted(recommendations, key=lambda r: r.title):
            key = rec.title
            if key not in seen:
                seen.add(key)
                unique.append(rec)
        return unique

    @staticmethod
    def _id(issue: DiagnosticIssue, key: str) -> UUID:
        """Create a stable recommendation identity from deterministic inputs."""
        return uuid5(NAMESPACE_URL, f"autodba:recommendation:{issue.issue_id}:{key}")

    @staticmethod
    def _quote_identifier(value: str) -> str:
        """Quote a PostgreSQL identifier from untrusted plan metadata."""
        return '"' + value.replace('"', '""') + '"'

    @staticmethod
    def _slug(value: str) -> str:
        """Create a bounded identifier fragment."""
        slug = re.sub(r"[^a-zA-Z0-9_]+", "_", value).strip("_").lower()
        return (slug or "object")[:40]
