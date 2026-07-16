"""FastAPI dependency providers forming the application composition root."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.analyze_query import AnalyzeQueryUseCase
from app.core.postgres_url import build_postgres_dsn
from app.core.security import decrypt_password
from app.infrastructure.database.session import get_session
from app.infrastructure.parsers.explain_parser import parse_explain_json
from app.infrastructure.persistence.repositories import (
    SQLAlchemyAnalysisRepository,
    SQLAlchemyConnectionRepository,
)
from app.infrastructure.persistence.rule_configuration_reader import (
    SQLAlchemyRuleConfigurationReader,
)
from app.infrastructure.postgres.collector import collect_explain_json, collect_metadata


async def provide_session() -> AsyncIterator[AsyncSession]:
    """Yield one request-scoped metadata session."""
    async with get_session() as session:
        yield session


SessionDependency = Annotated[AsyncSession, Depends(provide_session)]


def provide_analyze_query_use_case(session: SessionDependency) -> AnalyzeQueryUseCase:
    """Compose the analyze-query use case from concrete adapters."""
    return AnalyzeQueryUseCase(
        connection_repository=SQLAlchemyConnectionRepository(session),
        analysis_repository=SQLAlchemyAnalysisRepository(session),
        rule_configuration_reader=SQLAlchemyRuleConfigurationReader(session),
        explain_collector=collect_explain_json,
        metadata_collector=collect_metadata,
        plan_parser=parse_explain_json,
        password_decryptor=decrypt_password,
        dsn_builder=build_postgres_dsn,
    )


AnalyzeQueryDependency = Annotated[AnalyzeQueryUseCase, Depends(provide_analyze_query_use_case)]
