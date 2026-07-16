"""SQLAlchemy rule-configuration query adapter."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.rules.base import RuleConfiguration
from app.infrastructure.persistence.models import RuleConfigurationModel, RuleDefinitionModel


class SQLAlchemyRuleConfigurationReader:
    """Load stable rule configuration keyed by rule identifier."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def load(self) -> dict[str, RuleConfiguration]:
        result = await self._session.execute(
            select(
                RuleDefinitionModel.identifier,
                RuleConfigurationModel.enabled,
                RuleConfigurationModel.threshold_json,
            )
            .join(
                RuleConfigurationModel,
                RuleConfigurationModel.rule_definition_id == RuleDefinitionModel.id,
            )
            .order_by(RuleDefinitionModel.identifier)
        )
        return {
            identifier: RuleConfiguration(enabled=enabled, thresholds=thresholds or {})
            for identifier, enabled, thresholds in result.all()
        }
