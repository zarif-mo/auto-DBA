from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel


class ReportSummary(BaseModel):
    reportId: UUID
    analysisId: UUID
    summary: str
    findings: dict[str, Any]
    renderedMarkdown: str
    createdAt: str


class ReportResponse(BaseModel):
    success: bool
    data: ReportSummary
