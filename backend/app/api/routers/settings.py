"""Application settings endpoints."""

from fastapi import APIRouter
from sqlalchemy import select

from app.api.schemas.settings import SettingsResponse, SettingsUpdateRequest
from app.core.settings import get_settings
from app.infrastructure.database.session import get_session
from app.infrastructure.persistence.models import ApplicationSettingModel

router = APIRouter(prefix=f"{get_settings().api_v1_prefix}/settings", tags=["Settings"])


@router.get("", response_model=SettingsResponse)
async def list_settings() -> SettingsResponse:
    async with get_session() as session:
        result = await session.execute(
            select(ApplicationSettingModel).order_by(ApplicationSettingModel.key)
        )
        values = {item.key: item.value for item in result.scalars().all()}
    return SettingsResponse(success=True, data=values)


@router.put("", response_model=SettingsResponse)
async def update_settings(request: SettingsUpdateRequest) -> SettingsResponse:
    async with get_session() as session:
        for key in sorted(request.values):
            item = await session.get(ApplicationSettingModel, key)
            if item is None:
                session.add(ApplicationSettingModel(key=key, value=request.values[key]))
            else:
                item.value = request.values[key]
        await session.commit()
    return SettingsResponse(success=True, data=request.values)
