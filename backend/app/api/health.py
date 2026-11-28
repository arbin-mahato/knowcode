from fastapi import APIRouter

from app.core.config import settings
from app.db.session import check_db_health
from app.queue.redis import check_redis_health

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check():
    """Health check endpoint checking application, DB, pgvector, and Redis status."""
    db_status = await check_db_health()
    redis_status = check_redis_health()

    overall_healthy = (
        db_status.get("status") == "healthy"
        and redis_status.get("status") == "healthy"
    )

    return {
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "ok" if overall_healthy else "degraded",
        "environment": settings.ENVIRONMENT,
        "ai_provider": {
            "model": settings.GROQ_MODEL,
            "groq_configured": bool(settings.GROQ_API_KEY),
        },
        "components": {
            "database": db_status,
            "redis": redis_status,
        },
    }


@router.get("/ping")
async def ping():
    """Lightweight readiness check."""
    return {"ping": "pong", "service": settings.PROJECT_NAME}
