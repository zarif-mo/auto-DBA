"""Application settings API schemas."""

from typing import Any

from pydantic import BaseModel, Field


class SettingsUpdateRequest(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)


class SettingsResponse(BaseModel):
    success: bool
    data: dict[str, Any]
