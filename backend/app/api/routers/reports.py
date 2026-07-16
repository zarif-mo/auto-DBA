from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse

from app.api.schemas.reports import ReportResponse
from app.application.services.reporting import build_markdown_report
from app.domain.repositories import AnalysisRepository, ReportRepository
from app.infrastructure.database.session import get_session
from app.infrastructure.persistence.repositories import (
    SQLAlchemyAnalysisRepository,
    SQLAlchemyReportRepository,
)

router = APIRouter(prefix="/api/v1/reports", tags=["Reports"])


@router.post("/{analysis_id}", response_model=ReportResponse)
async def generate_report(analysis_id: UUID) -> dict:
    async with get_session() as session:
        analysis_repo: AnalysisRepository = SQLAlchemyAnalysisRepository(session)
        report_repo: ReportRepository = SQLAlchemyReportRepository(session)

        analysis = await analysis_repo.get_by_id(analysis_id)
        if analysis is None:
            raise HTTPException(status_code=404, detail="Analysis not found.")

        report = await report_repo.get_by_analysis_id(analysis_id)
        if report is not None:
            return {"success": True, "data": report}

        summary, findings, rendered_markdown = build_markdown_report(analysis)
        saved = await report_repo.save_report(
            analysis_id=analysis_id,
            summary=summary,
            findings=findings,
            rendered_markdown=rendered_markdown,
        )
        return {"success": True, "data": saved}


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report(report_id: UUID) -> dict:
    async with get_session() as session:
        report_repo: ReportRepository = SQLAlchemyReportRepository(session)
        report = await report_repo.get_by_id(report_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Report not found.")
        return {"success": True, "data": report}


@router.get("/{report_id}/export", response_class=PlainTextResponse)
async def export_report(
    report_id: UUID, format: str = Query("markdown", pattern="^(markdown|md)$")
) -> PlainTextResponse:
    async with get_session() as session:
        report_repo: ReportRepository = SQLAlchemyReportRepository(session)
        report = await report_repo.get_by_id(report_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Report not found.")

        if format.lower() in {"markdown", "md"}:
            return PlainTextResponse(report["renderedMarkdown"], media_type="text/markdown")
        raise HTTPException(status_code=400, detail="Only markdown export is supported.")
