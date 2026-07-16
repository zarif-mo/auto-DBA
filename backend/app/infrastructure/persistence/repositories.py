from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.analysis import Analysis, AnalysisStatus, ExecutionMode
from app.domain.entities.benchmark import BenchmarkResult
from app.domain.entities.connection import PostgresConnection
from app.domain.entities.diagnostic_issue import DiagnosticIssue
from app.domain.entities.health_report import HealthReport
from app.domain.entities.query_model import QueryModel
from app.domain.entities.recommendation import (
    ExpectedImpact,
    ImplementationDifficulty,
    Recommendation,
    RecommendationCategory,
)
from app.domain.repositories import (
    AnalysisRepository,
    BenchmarkRepository,
    ConnectionRepository,
    ReportRepository,
)
from app.domain.value_objects.confidence import Confidence
from app.domain.value_objects.health_score import HealthScore
from app.domain.value_objects.priority import Priority
from app.domain.value_objects.severity import Severity
from app.infrastructure.parsers.explain_parser import parse_explain_json
from app.infrastructure.persistence.models import (
    AnalysisModel,
    BenchmarkResultModel,
    DiagnosticIssueModel,
    ExecutionPlanModel,
    HealthReportModel,
    PostgresConnectionModel,
    RecommendationModel,
    ReportModel,
)


class SQLAlchemyConnectionRepository(ConnectionRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, connection: PostgresConnection, password: str) -> PostgresConnection:
        model = PostgresConnectionModel(
            id=connection.id,
            name=connection.name,
            host=connection.host,
            port=connection.port,
            database_name=connection.database_name,
            username=connection.username,
            encrypted_password=password,
            ssl_mode=connection.ssl_mode,
            connect_timeout=connection.connect_timeout,
            postgres_version=connection.postgres_version,
            is_active=connection.is_active,
        )
        self._session.add(model)
        await self._session.commit()
        await self._session.refresh(model)
        return connection

    async def get_by_id(self, connection_id: UUID) -> PostgresConnection | None:
        stmt = select(PostgresConnectionModel).where(PostgresConnectionModel.id == connection_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        if model is None:
            return None
        return PostgresConnection(
            id=model.id,
            name=model.name,
            host=model.host,
            port=model.port,
            database_name=model.database_name,
            username=model.username,
            ssl_mode=model.ssl_mode,
            connect_timeout=model.connect_timeout,
            is_active=model.is_active,
            postgres_version=model.postgres_version,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    async def get_password(self, connection_id: UUID) -> str | None:
        stmt = select(PostgresConnectionModel.encrypted_password).where(
            PostgresConnectionModel.id == connection_id
        )
        result = await self._session.execute(stmt)
        record = result.scalar_one_or_none()
        return record

    async def list_all(self) -> list[PostgresConnection]:
        stmt = select(PostgresConnectionModel).order_by(PostgresConnectionModel.name)
        result = await self._session.execute(stmt)
        return [
            PostgresConnection(
                id=model.id,
                name=model.name,
                host=model.host,
                port=model.port,
                database_name=model.database_name,
                username=model.username,
                ssl_mode=model.ssl_mode,
                connect_timeout=model.connect_timeout,
                is_active=model.is_active,
                postgres_version=model.postgres_version,
                created_at=model.created_at,
                updated_at=model.updated_at,
            )
            for model in result.scalars().all()
        ]

    async def update(
        self, connection: PostgresConnection, password: str | None = None
    ) -> PostgresConnection:
        stmt = (
            update(PostgresConnectionModel)
            .where(PostgresConnectionModel.id == connection.id)
            .values(
                name=connection.name,
                host=connection.host,
                port=connection.port,
                database_name=connection.database_name,
                username=connection.username,
                ssl_mode=connection.ssl_mode,
                connect_timeout=connection.connect_timeout,
                is_active=connection.is_active,
                postgres_version=connection.postgres_version,
                updated_at=datetime.now(UTC),
            )
        )
        if password is not None:
            stmt = stmt.values(encrypted_password=password)
        await self._session.execute(stmt)
        await self._session.commit()
        return connection

    async def delete(self, connection_id: UUID) -> bool:
        stmt = delete(PostgresConnectionModel).where(PostgresConnectionModel.id == connection_id)
        result = await self._session.execute(stmt)
        await self._session.commit()
        return result.rowcount > 0


class SQLAlchemyAnalysisRepository(AnalysisRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, analysis: Analysis) -> Analysis:
        # Callers commonly load the connection and rule configuration first,
        # which opens SQLAlchemy's implicit read transaction. Close that unit
        # before starting the atomic analysis write transaction.
        if self._session.in_transaction():
            await self._session.commit()
        async with self._session.begin():
            analysis_model = AnalysisModel(
                id=analysis.analysis_id,
                connection_id=analysis.connection_id,
                sql_query=analysis.sql_query,
                query_fingerprint=analysis.query_fingerprint,
                analysis_status=analysis.status.value,
                postgres_version=analysis.postgres_version,
                execution_mode=analysis.execution_mode.value,
                analysis_duration_ms=analysis.analysis_duration_ms,
                parser_duration_ms=analysis.parser_duration_ms,
                diagnostic_duration_ms=analysis.diagnostic_duration_ms,
                recommendation_duration_ms=analysis.recommendation_duration_ms,
                started_at=analysis.started_at,
                completed_at=analysis.completed_at,
            )
            self._session.add(analysis_model)

            if analysis.execution_plan is not None:
                plan = analysis.execution_plan
                plan_model = ExecutionPlanModel(
                    analysis_id=analysis.analysis_id,
                    raw_json=plan.raw_json,
                    planning_time_ms=plan.planning_time_ms,
                    execution_time_ms=plan.execution_time_ms,
                    total_cost=plan.execution_cost,
                    root_operator=plan.root_operator.operator_type if plan.root_operator else None,
                )
                self._session.add(plan_model)

            for issue in analysis.issues:
                issue_model = DiagnosticIssueModel(
                    id=issue.issue_id,
                    analysis_id=analysis.analysis_id,
                    issue_type=issue.issue_type,
                    severity=str(issue.severity),
                    priority=str(issue.priority),
                    confidence=issue.confidence.value,
                    rule_identifier=issue.rule_identifier,
                    evidence=issue.evidence,
                    affected_operator=issue.affected_operator,
                    affected_table=issue.affected_table,
                    affected_index=issue.affected_index,
                    created_at=issue.detected_at,
                )
                self._session.add(issue_model)

            for recommendation in analysis.recommendations:
                recommendation_model = RecommendationModel(
                    id=recommendation.recommendation_id,
                    analysis_id=analysis.analysis_id,
                    issue_id=(
                        recommendation.related_issue_ids[0]
                        if recommendation.related_issue_ids
                        else None
                    ),
                    related_issue_ids=(
                        [str(i) for i in recommendation.related_issue_ids]
                        if recommendation.related_issue_ids
                        else None
                    ),
                    title=recommendation.title,
                    category=recommendation.category.value,
                    description=recommendation.description,
                    rationale=recommendation.rationale,
                    confidence=recommendation.confidence.value,
                    expected_impact=recommendation.expected_impact.value,
                    implementation_difficulty=recommendation.implementation_difficulty.value,
                    implementation_sql=recommendation.implementation_sql,
                    explanation_chain=recommendation.explanation_chain,
                )
                self._session.add(recommendation_model)

            if analysis.health_report is not None:
                health_model = HealthReportModel(
                    analysis_id=analysis.analysis_id,
                    query_health=analysis.health_report.query_health.value,
                    execution_health=analysis.health_report.execution_health.value,
                    index_health=analysis.health_report.index_health.value,
                    statistics_health=analysis.health_report.statistics_health.value,
                    planner_health=analysis.health_report.planner_health.value,
                    workload_health=analysis.health_report.workload_health.value,
                    database_health=analysis.health_report.database_health.value,
                    calculated_at=analysis.health_report.calculated_at,
                )
                self._session.add(health_model)

        return analysis

    async def get_by_id(self, analysis_id: UUID) -> Analysis | None:
        stmt = select(AnalysisModel).where(AnalysisModel.id == analysis_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        if model is None:
            return None

        plan_stmt = select(ExecutionPlanModel).where(ExecutionPlanModel.analysis_id == analysis_id)
        plan_result = await self._session.execute(plan_stmt)
        plan_model = plan_result.scalar_one_or_none()
        execution_plan = None
        query_model = None
        if plan_model is not None:
            execution_plan = parse_explain_json(plan_model.raw_json.get("explain", []))
            query_model = QueryModel.from_execution_plan(model.sql_query, execution_plan)

        issue_stmt = (
            select(DiagnosticIssueModel)
            .where(DiagnosticIssueModel.analysis_id == analysis_id)
            .order_by(DiagnosticIssueModel.rule_identifier, DiagnosticIssueModel.id)
        )
        issue_result = await self._session.execute(issue_stmt)
        issues = [
            DiagnosticIssue(
                issue_id=issue_model.id,
                issue_type=issue_model.issue_type,
                severity=Severity.from_string(issue_model.severity),
                priority=Priority.from_string(issue_model.priority),
                confidence=Confidence(issue_model.confidence),
                rule_identifier=issue_model.rule_identifier,
                evidence=issue_model.evidence,
                affected_operator=issue_model.affected_operator,
                affected_table=issue_model.affected_table,
                affected_index=issue_model.affected_index,
                detected_at=issue_model.created_at,
            )
            for issue_model in issue_result.scalars().all()
        ]

        recommendation_stmt = (
            select(RecommendationModel)
            .where(RecommendationModel.analysis_id == analysis_id)
            .order_by(RecommendationModel.title, RecommendationModel.id)
        )
        recommendation_result = await self._session.execute(recommendation_stmt)
        recommendations = [
            Recommendation(
                recommendation_id=recommendation_model.id,
                title=recommendation_model.title,
                description=recommendation_model.description,
                category=RecommendationCategory(recommendation_model.category),
                confidence=Confidence(recommendation_model.confidence),
                expected_impact=ExpectedImpact(recommendation_model.expected_impact),
                implementation_difficulty=ImplementationDifficulty(
                    recommendation_model.implementation_difficulty
                ),
                rationale=recommendation_model.rationale,
                related_issue_ids=tuple(
                    UUID(item) for item in recommendation_model.related_issue_ids or []
                ),
                implementation_sql=recommendation_model.implementation_sql,
                explanation_chain=recommendation_model.explanation_chain or {},
            )
            for recommendation_model in recommendation_result.scalars().all()
        ]

        health_stmt = select(HealthReportModel).where(HealthReportModel.analysis_id == analysis_id)
        health_result = await self._session.execute(health_stmt)
        health_model = health_result.scalar_one_or_none()
        health_report = None
        if health_model is not None:
            health_report = HealthReport(
                query_health=HealthScore(health_model.query_health),
                execution_health=HealthScore(health_model.execution_health),
                index_health=HealthScore(health_model.index_health),
                statistics_health=HealthScore(health_model.statistics_health),
                planner_health=HealthScore(health_model.planner_health),
                workload_health=HealthScore(health_model.workload_health),
                database_health=HealthScore(health_model.database_health),
                calculated_at=health_model.calculated_at,
            )

        return Analysis(
            analysis_id=model.id,
            connection_id=model.connection_id,
            sql_query=model.sql_query,
            query_fingerprint=model.query_fingerprint,
            status=AnalysisStatus(model.analysis_status),
            postgres_version=model.postgres_version,
            execution_mode=ExecutionMode(model.execution_mode),
            analysis_duration_ms=model.analysis_duration_ms,
            parser_duration_ms=model.parser_duration_ms,
            diagnostic_duration_ms=model.diagnostic_duration_ms,
            recommendation_duration_ms=model.recommendation_duration_ms,
            started_at=model.started_at,
            completed_at=model.completed_at,
            created_by=None,
            query_model=query_model,
            execution_plan=execution_plan,
            issues=issues,
            recommendations=recommendations,
            health_report=health_report,
        )

    async def list_analyses(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        connection_id: UUID | None = None,
        query_fingerprint: str | None = None,
        sort: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> tuple[list[Analysis], int]:
        stmt = select(AnalysisModel)
        if status:
            stmt = stmt.where(AnalysisModel.analysis_status == status)
        if connection_id:
            stmt = stmt.where(AnalysisModel.connection_id == connection_id)
        if query_fingerprint:
            stmt = stmt.where(AnalysisModel.query_fingerprint == query_fingerprint)
        if date_from:
            stmt = stmt.where(AnalysisModel.created_at >= date_from)
        if date_to:
            stmt = stmt.where(AnalysisModel.created_at <= date_to)
        count_stmt = select(func.count()).select_from(AnalysisModel)
        if status:
            count_stmt = count_stmt.where(AnalysisModel.analysis_status == status)
        if connection_id:
            count_stmt = count_stmt.where(AnalysisModel.connection_id == connection_id)
        if query_fingerprint:
            count_stmt = count_stmt.where(AnalysisModel.query_fingerprint == query_fingerprint)
        if date_from:
            count_stmt = count_stmt.where(AnalysisModel.created_at >= date_from)
        if date_to:
            count_stmt = count_stmt.where(AnalysisModel.created_at <= date_to)
        total_query = await self._session.execute(count_stmt)
        total_rows = int(total_query.scalar_one())
        sort_field, _, sort_direction = (sort or "createdAt:desc").partition(":")
        sort_columns = {
            "createdAt": AnalysisModel.created_at,
            "completedAt": AnalysisModel.completed_at,
            "duration": AnalysisModel.analysis_duration_ms,
            "healthScore": HealthReportModel.database_health,
        }
        sort_column = sort_columns.get(sort_field, AnalysisModel.created_at)
        if sort_field == "healthScore":
            stmt = stmt.outerjoin(
                HealthReportModel, HealthReportModel.analysis_id == AnalysisModel.id
            )
        ordering = sort_column.asc() if sort_direction.lower() == "asc" else sort_column.desc()
        stmt = stmt.order_by(ordering, AnalysisModel.id.asc())
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        result = await self._session.execute(stmt)
        rows = [
            Analysis(
                analysis_id=model.id,
                connection_id=model.connection_id,
                sql_query=model.sql_query,
                query_fingerprint=model.query_fingerprint,
                status=AnalysisStatus(model.analysis_status),
                postgres_version=model.postgres_version,
                execution_mode=ExecutionMode(model.execution_mode),
                analysis_duration_ms=model.analysis_duration_ms,
                parser_duration_ms=model.parser_duration_ms,
                diagnostic_duration_ms=model.diagnostic_duration_ms,
                recommendation_duration_ms=model.recommendation_duration_ms,
                started_at=model.started_at,
                completed_at=model.completed_at,
                created_by=None,
            )
            for model in result.scalars().all()
        ]
        return rows, total_rows

    async def delete(self, analysis_id: UUID) -> bool:
        stmt = delete(AnalysisModel).where(AnalysisModel.id == analysis_id)
        result = await self._session.execute(stmt)
        await self._session.commit()
        return result.rowcount > 0


class SQLAlchemyBenchmarkRepository(BenchmarkRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, benchmark: BenchmarkResult) -> BenchmarkResult:
        model = BenchmarkResultModel(
            id=benchmark.id,
            analysis_id=benchmark.analysis_id,
            baseline_analysis_id=benchmark.baseline_analysis_id,
            optimized_analysis_id=benchmark.optimized_analysis_id,
            baseline_execution_ms=float(benchmark.baseline_execution_ms),
            optimized_execution_ms=float(benchmark.optimized_execution_ms),
            execution_improvement_percent=float(benchmark.execution_improvement_percent),
            planning_improvement_percent=float(benchmark.planning_improvement_percent),
            buffer_improvement_percent=float(benchmark.buffer_improvement_percent),
            notes=benchmark.notes,
        )
        self._session.add(model)
        await self._session.commit()
        await self._session.refresh(model)
        return BenchmarkResult(
            id=model.id,
            analysis_id=model.analysis_id,
            baseline_analysis_id=model.baseline_analysis_id,
            optimized_analysis_id=model.optimized_analysis_id,
            baseline_execution_ms=float(model.baseline_execution_ms),
            optimized_execution_ms=float(model.optimized_execution_ms),
            execution_improvement_percent=float(model.execution_improvement_percent),
            planning_improvement_percent=float(model.planning_improvement_percent),
            buffer_improvement_percent=float(model.buffer_improvement_percent),
            notes=model.notes,
            created_at=model.created_at,
        )

    async def get_by_id(self, benchmark_id: UUID) -> BenchmarkResult | None:
        stmt = select(BenchmarkResultModel).where(BenchmarkResultModel.id == benchmark_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        if model is None:
            return None
        return BenchmarkResult(
            id=model.id,
            analysis_id=model.analysis_id,
            baseline_analysis_id=model.baseline_analysis_id,
            optimized_analysis_id=model.optimized_analysis_id,
            baseline_execution_ms=float(model.baseline_execution_ms),
            optimized_execution_ms=float(model.optimized_execution_ms),
            execution_improvement_percent=float(model.execution_improvement_percent),
            planning_improvement_percent=float(model.planning_improvement_percent),
            buffer_improvement_percent=float(model.buffer_improvement_percent),
            notes=model.notes,
            created_at=model.created_at,
        )


class SQLAlchemyReportRepository(ReportRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_analysis_id(self, analysis_id: UUID) -> dict[str, Any] | None:
        stmt = select(ReportModel).where(ReportModel.analysis_id == analysis_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        if model is None:
            return None
        return {
            "reportId": str(model.id),
            "analysisId": str(model.analysis_id),
            "summary": model.summary,
            "findings": model.findings,
            "renderedMarkdown": model.rendered_markdown,
            "createdAt": model.created_at.isoformat(),
        }

    async def get_by_id(self, report_id: UUID) -> dict[str, Any] | None:
        stmt = select(ReportModel).where(ReportModel.id == report_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        if model is None:
            return None
        return {
            "reportId": str(model.id),
            "analysisId": str(model.analysis_id),
            "summary": model.summary,
            "findings": model.findings,
            "renderedMarkdown": model.rendered_markdown,
            "createdAt": model.created_at.isoformat(),
        }

    async def save_report(
        self,
        analysis_id: UUID,
        summary: str,
        findings: dict[str, Any],
        rendered_markdown: str,
    ) -> dict[str, Any]:
        model = ReportModel(
            analysis_id=analysis_id,
            summary=summary,
            findings=findings,
            rendered_markdown=rendered_markdown,
        )
        self._session.add(model)
        await self._session.commit()
        await self._session.refresh(model)
        return {
            "reportId": str(model.id),
            "analysisId": str(model.analysis_id),
            "summary": model.summary,
            "findings": model.findings,
            "renderedMarkdown": model.rendered_markdown,
            "createdAt": model.created_at.isoformat(),
        }
