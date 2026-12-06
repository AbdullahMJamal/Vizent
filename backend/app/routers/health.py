from fastapi import APIRouter

from app.core.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    settings = get_settings()
    return {
        "status": "ok",
        "service": "vizent-api",
        "app": settings.app_name,
        "tagline": settings.app_tagline,
        "demo_mode": settings.demo_mode,
        "project_configured": bool(settings.gcp_project_id),
    }
