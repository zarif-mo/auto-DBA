from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from app.api.dependencies.providers import AnalyzeQueryDependency
from app.api.schemas.analyses import CreateAnalysisRequest
from app.application.dto.analysis import AnalyzeQueryCommand
from app.domain.exceptions import ConnectionNotFoundError
from app.domain.services.diagnosis_engine import DiagnosisEngine
from app.infrastructure.database.session import get_session
from app.infrastructure.persistence.repositories import (
    SQLAlchemyAnalysisRepository,
)

router = APIRouter(prefix="/api/v1/analyses", tags=["Analyses"])


@router.post("", response_model=dict)
async def start_analysis(request: CreateAnalysisRequest, use_case: AnalyzeQueryDependency) -> dict:
    try:
        analysis = await use_case.execute(
            AnalyzeQueryCommand(
                connection_id=request.connectionId, sql=request.sql, analyze=request.analyze
            )
        )
    except ConnectionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
    return {"success": True, "data": {"analysisId": analysis.analysis_id}}


@router.get("/{analysis_id}", response_model=dict)
async def get_analysis(analysis_id: UUID) -> dict:
    async with get_session() as session:
        analysis_repo = SQLAlchemyAnalysisRepository(session)
        analysis = await analysis_repo.get_by_id(analysis_id)
        if analysis is None:
            raise HTTPException(status_code=404, detail="Analysis not found.")
        return {
            "success": True,
            "data": {
                "analysisId": str(analysis.analysis_id),
                "connectionId": str(analysis.connection_id),
                "sqlQuery": analysis.sql_query,
                "status": analysis.status.value,
                "queryFingerprint": analysis.query_fingerprint,
                "postgresVersion": analysis.postgres_version,
                "executionMode": analysis.execution_mode.value,
                "query": (
                    {
                        "queryType": analysis.query_model.query_type.value,
                        "referencedTables": list(analysis.query_model.referenced_tables),
                        "referencedColumns": list(analysis.query_model.referenced_columns),
                        "predicates": list(analysis.query_model.predicates),
                        "joins": [
                            {
                                "joinType": join.join_type,
                                "leftTable": join.left_table,
                                "rightTable": join.right_table,
                                "condition": join.condition,
                            }
                            for join in analysis.query_model.joins
                        ],
                        "groupBy": list(analysis.query_model.group_by),
                        "orderBy": list(analysis.query_model.order_by),
                        "limit": analysis.query_model.limit_value,
                        "estimatedCost": analysis.query_model.estimated_cost,
                        "estimatedRows": analysis.query_model.estimated_rows,
                    }
                    if analysis.query_model
                    else None
                ),
                "executionPlan": (
                    analysis.execution_plan.to_dict() if analysis.execution_plan else None
                ),
                "healthReport": (
                    analysis.health_report.to_dict() if analysis.health_report else None
                ),
                "issues": [issue.to_dict() for issue in analysis.issues],
                "diagnoses": [
                    diagnosis.to_dict() for diagnosis in DiagnosisEngine().diagnose(analysis.issues)
                ],
                "recommendations": [rec.to_dict() for rec in analysis.recommendations],
                "startedAt": analysis.started_at.isoformat() if analysis.started_at else None,
                "completedAt": analysis.completed_at.isoformat() if analysis.completed_at else None,
            },
        }


@router.get("", response_model=dict)
async def list_analyses(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: str | None = None,
    connectionId: UUID | None = None,
    queryFingerprint: str | None = None,
    sort: str | None = None,
    dateFrom: datetime | None = None,
    dateTo: datetime | None = None,
) -> dict:
    async with get_session() as session:
        analysis_repo = SQLAlchemyAnalysisRepository(session)
        analyses, total = await analysis_repo.list_analyses(
            page=page,
            page_size=page_size,
            status=status,
            connection_id=connectionId,
            query_fingerprint=queryFingerprint,
            sort=sort,
            date_from=dateFrom,
            date_to=dateTo,
        )
        return {
            "success": True,
            "data": {
                "items": [
                    {
                        "analysisId": str(item.analysis_id),
                        "connectionId": str(item.connection_id),
                        "sqlQuery": item.sql_query,
                        "status": item.status.value,
                        "startedAt": item.started_at.isoformat() if item.started_at else None,
                        "completedAt": item.completed_at.isoformat() if item.completed_at else None,
                    }
                    for item in analyses
                ],
                "total": total,
                "page": page,
                "pageSize": page_size,
            },
        }


@router.delete("/{analysis_id}", response_model=dict)
async def delete_analysis(analysis_id: UUID) -> dict:
    async with get_session() as session:
        analysis_repo = SQLAlchemyAnalysisRepository(session)
        deleted = await analysis_repo.delete(analysis_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Analysis not found.")
        return {"success": True, "data": {"deleted": True}}
