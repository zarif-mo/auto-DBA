from fastapi import APIRouter

from app.core.settings import get_settings

router = APIRouter(prefix=f"{get_settings().api_v1_prefix}/health", tags=["Health"])


@router.get("", summary="Health check", response_model=dict)
async def health_check() -> dict:
    return {"success": True, "data": {"status": "ok"}}


ready_router = APIRouter(prefix=f"{get_settings().api_v1_prefix}/ready", tags=["Health"])


@ready_router.get("", summary="Readiness probe", response_model=dict)
async def readiness_check() -> dict:
    from sqlalchemy import text

    from app.infrastructure.database.session import get_session

    try:
        async with get_session() as session:
            await session.execute(text("SELECT 1"))
    except Exception as exc:
        from fastapi import HTTPException

        raise HTTPException(status_code=503, detail="Metadata database is unavailable.") from exc
    return {"success": True, "data": {"status": "ready"}}
