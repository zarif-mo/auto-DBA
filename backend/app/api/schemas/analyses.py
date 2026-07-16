from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field


class CreateAnalysisRequest(BaseModel):
    connectionId: UUID
    sql: str = Field(min_length=1, max_length=100_000)
    analyze: bool = True


class AnalysisIdResponse(BaseModel):
    analysisId: UUID
