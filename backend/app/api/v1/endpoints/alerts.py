"""
Alert management endpoints.
"""
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.alert import (
    AlertCreate,
    AlertResponse,
    AlertTriggerResponse,
    AlertUpdate,
)
from app.api.schemas.common import MessageResponse, PaginatedResponse
from app.core.deps import CacheDep, CurrentUser, PaginationDep, SessionDep
from app.models.alert import Alert, AlertStatus
from app.services.alert_service import AlertService
from app.services.subscription_service import SubscriptionService

router = APIRouter()


@router.get("", response_model=PaginatedResponse[AlertResponse])
async def list_alerts(
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
    pagination: PaginationDep,
    status: AlertStatus | None = None,
) -> dict:
    """
    List alerts for current user.

    Returns a paginated list of alerts.
    """
    offset, limit = pagination
    alert_service = AlertService(session, cache)

    alerts = await alert_service.list_by_user(
        current_user.id,
        status=status,
        offset=offset,
        limit=limit,
    )

    total = len(alerts)
    total_pages = (total + limit - 1) // limit
    page = offset // limit + 1

    return {
        "items": alerts,
        "total": total,
        "page": page,
        "page_size": limit,
        "total_pages": total_pages,
    }


@router.post("", response_model=AlertResponse, status_code=201)
async def create_alert(
    data: AlertCreate,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> Alert:
    """
    Create a new alert.

    Creates a new property alert with the specified criteria.
    """
    # Check subscription limits
    sub_service = SubscriptionService(session, cache)
    limits = await sub_service.check_user_limits(current_user.id)

    if not limits["can_create_alert"]:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Alert limit reached. Please upgrade your subscription.",
        )

    alert_service = AlertService(session, cache)

    alert = await alert_service.create(
        current_user.id,
        data,
    )

    return alert


@router.get("/{alert_id}", response_model=AlertResponse)
async def get_alert(
    alert_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> Alert:
    """
    Get alert by ID.

    Returns details of a specific alert.
    """
    alert_service = AlertService(session, cache)

    alert = await alert_service.get_by_id(alert_id)

    if not alert:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found",
        )

    # Check ownership
    if alert.user_id != current_user.id and not current_user.is_admin:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this alert",
        )

    return alert


@router.patch("/{alert_id}", response_model=AlertResponse)
async def update_alert(
    alert_id: uuid.UUID,
    data: AlertUpdate,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> Alert:
    """
    Update alert.

    Updates criteria and settings for an existing alert.
    """
    alert_service = AlertService(session, cache)

    alert = await alert_service.get_by_id(alert_id)

    if not alert:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found",
        )

    # Check ownership
    if alert.user_id != current_user.id and not current_user.is_admin:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this alert",
        )

    updated_alert = await alert_service.update(alert, data)

    return updated_alert


@router.delete("/{alert_id}")
async def delete_alert(
    alert_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> MessageResponse:
    """
    Delete alert.

    Permanently removes an alert.
    """
    alert_service = AlertService(session, cache)

    alert = await alert_service.get_by_id(alert_id)

    if not alert:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found",
        )

    # Check ownership
    if alert.user_id != current_user.id and not current_user.is_admin:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this alert",
        )

    await alert_service.delete(alert)

    return MessageResponse(message="Alert deleted successfully")


@router.post("/{alert_id}/pause", response_model=AlertResponse)
async def pause_alert(
    alert_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> Alert:
    """
    Pause alert.

    Temporarily disables an alert without deleting it.
    """
    alert_service = AlertService(session, cache)

    alert = await alert_service.get_by_id(alert_id)

    if not alert:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found",
        )

    # Check ownership
    if alert.user_id != current_user.id and not current_user.is_admin:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this alert",
        )

    paused_alert = await alert_service.pause(alert)

    return paused_alert


@router.post("/{alert_id}/resume", response_model=AlertResponse)
async def resume_alert(
    alert_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> Alert:
    """
    Resume alert.

    Reactivates a paused alert.
    """
    alert_service = AlertService(session, cache)

    alert = await alert_service.get_by_id(alert_id)

    if not alert:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found",
        )

    # Check ownership
    if alert.user_id != current_user.id and not current_user.is_admin:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this alert",
        )

    resumed_alert = await alert_service.resume(alert)

    return resumed_alert


@router.get("/{alert_id}/triggers", response_model=PaginatedResponse[AlertTriggerResponse])
async def list_alert_triggers(
    alert_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    pagination: PaginationDep,
) -> dict:
    """
    List alert trigger history.

    Returns historical trigger events for an alert.
    """
    from sqlalchemy import select

    # Verify alert ownership
    alert_result = await session.execute(
        select(Alert).where(Alert.id == alert_id)
    )
    alert = alert_result.scalar_one_or_none()

    if not alert:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found",
        )

    if alert.user_id != current_user.id and not current_user.is_admin:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this alert",
        )

    from app.models.alert import AlertTrigger

    offset, limit = pagination

    # Get triggers
    result = await session.execute(
        select(AlertTrigger)
        .where(AlertTrigger.alert_id == alert_id)
        .order_by(AlertTrigger.triggered_at.desc())
        .offset(offset)
        .limit(limit)
    )
    triggers = result.scalars().all()

    # Get total count
    from sqlalchemy import func

    count_result = await session.execute(
        select(func.count())
        .select_from(AlertTrigger)
        .where(AlertTrigger.alert_id == alert_id)
    )
    total = count_result.scalar()

    total_pages = (total + limit - 1) // limit
    page = offset // limit + 1

    return {
        "items": triggers,
        "total": total,
        "page": page,
        "page_size": limit,
        "total_pages": total_pages,
    }
