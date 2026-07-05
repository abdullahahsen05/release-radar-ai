from fastapi import APIRouter

from app.core.config import APP_VERSION, get_settings

router = APIRouter()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
async def ready() -> dict[str, str]:
    # DB connectivity check is added once the database layer exists (Phase 2).
    return {"status": "ready"}


@router.get("/version")
async def version() -> dict[str, str]:
    settings = get_settings()
    return {
        "name": settings.app_name,
        "version": APP_VERSION,
        "environment": settings.app_env,
    }
