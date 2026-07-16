from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.api.schemas.rules import (
    RuleConfigurationData,
    RuleConfigurationRequest,
    RuleConfigurationResponse,
    RuleMetadataEnvelope,
    RuleMetadataResponse,
    RulesListResponse,
)
from app.core.settings import get_settings
from app.domain.rules.registry import discover_rules
from app.infrastructure.database.session import get_session
from app.infrastructure.persistence.models import RuleConfigurationModel, RuleDefinitionModel

router = APIRouter(prefix=f"{get_settings().api_v1_prefix}/rules", tags=["Rules"])


@router.get("", response_model=RulesListResponse)
async def list_rules() -> RulesListResponse:
    registry = discover_rules()
    rules = [
        RuleMetadataResponse(
            identifier=rule.metadata.identifier,
            name=rule.metadata.name,
            category=rule.metadata.category.value,
            version=rule.metadata.version,
            description=rule.metadata.description,
            author=rule.metadata.author,
            enabledByDefault=rule.metadata.enabled_by_default,
        )
        for rule in registry.all_rules()
    ]
    return RulesListResponse(success=True, data=rules)


@router.get("/{rule_id}", response_model=RuleMetadataEnvelope)
async def get_rule(rule_id: str) -> RuleMetadataEnvelope:
    rule = discover_rules().get(rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rule not found.")
    metadata = rule.metadata
    return RuleMetadataEnvelope(
        success=True,
        data=RuleMetadataResponse(
            identifier=metadata.identifier,
            name=metadata.name,
            category=metadata.category.value,
            version=metadata.version,
            description=metadata.description,
            author=metadata.author,
            enabledByDefault=metadata.enabled_by_default,
        ),
    )


@router.put("/{rule_id}", response_model=RuleConfigurationResponse)
async def update_rule(rule_id: str, request: RuleConfigurationRequest) -> RuleConfigurationResponse:
    rule = discover_rules().get(rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rule not found.")
    async with get_session() as session:
        definition_result = await session.execute(
            select(RuleDefinitionModel).where(RuleDefinitionModel.identifier == rule_id)
        )
        definition = definition_result.scalar_one_or_none()
        if definition is None:
            metadata = rule.metadata
            definition = RuleDefinitionModel(
                id=uuid4(),
                identifier=metadata.identifier,
                name=metadata.name,
                category=metadata.category.value,
                version=metadata.version,
                description=metadata.description,
                default_enabled=metadata.enabled_by_default,
            )
            session.add(definition)
            await session.flush()
        configuration_result = await session.execute(
            select(RuleConfigurationModel).where(
                RuleConfigurationModel.rule_definition_id == definition.id
            )
        )
        configuration = configuration_result.scalar_one_or_none()
        if configuration is None:
            configuration = RuleConfigurationModel(
                id=uuid4(),
                rule_definition_id=definition.id,
                enabled=request.enabled,
                threshold_json=request.thresholds,
            )
            session.add(configuration)
        else:
            configuration.enabled = request.enabled
            configuration.threshold_json = request.thresholds
        await session.commit()
    return RuleConfigurationResponse(
        success=True,
        data=RuleConfigurationData(
            identifier=rule_id,
            enabled=request.enabled,
            thresholds=request.thresholds,
        ),
    )
