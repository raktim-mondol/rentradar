"""
API v1 router.
"""
from fastapi import APIRouter

from app.api.v1.endpoints import (
    alerts,
    auth,
    health,
    properties,
    subscriptions,
    users,
    webhooks,
)

api_router = APIRouter(prefix="/api/v1")

# Include all route modules
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(properties.router, prefix="/properties", tags=["Properties"])
api_router.include_router(alerts.router, prefix="/alerts", tags=["Alerts"])
api_router.include_router(
    subscriptions.router, prefix="/subscriptions", tags=["Subscriptions"]
)
api_router.include_router(webhooks.router, prefix="/webhooks", tags=["Webhooks"])
