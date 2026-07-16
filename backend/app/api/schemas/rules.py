from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class RuleMetadataResponse(BaseModel):
    identifier: str
    name: str
    category: str
    version: str
    description: str
    author: str
    enabledByDefault: bool


class RulesListResponse(BaseModel):
    success: bool
    data: list[RuleMetadataResponse]


class RuleMetadataEnvelope(BaseModel):
    success: bool
    data: RuleMetadataResponse


class RuleConfigurationRequest(BaseModel):
    enabled: bool
    thresholds: dict[str, float | int | bool | str] = Field(default_factory=dict)


class RuleConfigurationData(BaseModel):
    identifier: str
    enabled: bool
    thresholds: dict[str, Any]


class RuleConfigurationResponse(BaseModel):
    success: bool
    data: RuleConfigurationData
