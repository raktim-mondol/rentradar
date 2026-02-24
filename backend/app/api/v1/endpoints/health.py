"""
Health check endpoint.
"""
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.common import HealthResponse
from app.core.config import settings
from app.core.database import async_engine
from app.core.deps import SessionDep
from app.core.redis import get_cache

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check(
    session: SessionDep,
) -> HealthResponse:
    """
    Health check endpoint.

    Returns the status of the API and its dependencies.
    """
    # Check database
    db_status = "healthy"
    try:
        async with session.connection() as conn:
            await conn.execute("SELECT 1")
    except Exception:
        db_status = "unhealthy"

    # Check Redis
    redis_status = "healthy"
    try:
        cache = await get_cache()
        await cache.redis.ping()
    except Exception:
        redis_status = "unhealthy"

    return HealthResponse(
        status="healthy" if db_status == "healthy" and redis_status == "healthy" else "degraded",
        version=settings.app_version,
        environment=settings.environment,
        database=db_status,
        redis=redis_status,
    )


@router.get("/")
async def root() -> dict[str, Any]:
    """Root endpoint with API information."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "api_version": settings.api_version,
        "environment": settings.environment,
        "docs": "/docs",
        "redoc": "/redoc",
    }
