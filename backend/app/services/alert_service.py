"""
Alert service for alert-related business logic.
"""
import uuid
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.alert import AlertCreate, AlertUpdate
from app.core.redis import RedisCache, alert_cache_key
from app.models.alert import Alert, AlertStatus


class AlertService:
    """Service for alert-related operations."""

    def __init__(self, session: AsyncSession, cache: RedisCache):
        self.session = session
        self.cache = cache

    async def get_by_id(self, alert_id: str | uuid.UUID) -> Optional[Alert]:
        """
        Get alert by ID.

        Args:
            alert_id: Alert ID

        Returns:
            Alert or None
        """
        result = await self.session.execute(
            select(Alert).where(Alert.id == alert_id)
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        user_id: str | uuid.UUID,
        data: AlertCreate,
    ) -> Alert:
        """
        Create a new alert.

        Args:
            user_id: User ID
            data: Alert creation data

        Returns:
            Created alert
        """
        alert = Alert(**data.model_dump(), user_id=user_id)

        self.session.add(alert)
        await self.session.commit()
        await self.session.refresh(alert)

        return alert

    async def update(
        self,
        alert: Alert,
        data: AlertUpdate,
    ) -> Alert:
        """
        Update alert data.

        Args:
            alert: Alert to update
            data: Update data

        Returns:
            Updated alert
        """
        update_data = data.model_dump(exclude_unset=True)

        for field, value in update_data.items():
            if hasattr(alert, field) and value is not None:
                setattr(alert, field, value)

        await self.session.commit()
        await self.session.refresh(alert)

        # Invalidate cache
        await self.cache.delete(alert_cache_key(str(alert.id)))

        return alert

    async def delete(self, alert: Alert) -> None:
        """
        Delete an alert.

        Args:
            alert: Alert to delete
        """
        await self.session.delete(alert)
        await self.session.commit()

        # Invalidate cache
        await self.cache.delete(alert_cache_key(str(alert.id)))

    async def list_by_user(
        self,
        user_id: str | uuid.UUID,
        status: Optional[AlertStatus] = None,
        offset: int = 0,
        limit: int = 20,
    ) -> list[Alert]:
        """
        List alerts for a user.

        Args:
            user_id: User ID
            status: Optional status filter
            offset: Query offset
            limit: Query limit

        Returns:
            List of alerts
        """
        stmt = select(Alert).where(Alert.user_id == user_id)

        if status:
            stmt = stmt.where(Alert.status == status)

        stmt = stmt.order_by(Alert.created_at.desc()).offset(offset).limit(limit)

        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def pause(self, alert: Alert) -> Alert:
        """
        Pause an alert.

        Args:
            alert: Alert to pause

        Returns:
            Updated alert
        """
        alert.status = AlertStatus.PAUSED
        await self.session.commit()
        await self.session.refresh(alert)

        # Invalidate cache
        await self.cache.delete(alert_cache_key(str(alert.id)))

        return alert

    async def resume(self, alert: Alert) -> Alert:
        """
        Resume a paused alert.

        Args:
            alert: Alert to resume

        Returns:
            Updated alert
        """
        alert.status = AlertStatus.ACTIVE
        await self.session.commit()
        await self.session.refresh(alert)

        # Invalidate cache
        await self.cache.delete(alert_cache_key(str(alert.id)))

        return alert

    async def get_active_alerts(
        self,
        limit: int = 100,
    ) -> list[Alert]:
        """
        Get all active alerts for processing.

        Args:
            limit: Maximum number of alerts to return

        Returns:
            List of active alerts
        """
        result = await self.session.execute(
            select(Alert)
            .where(Alert.status == AlertStatus.ACTIVE)
            .order_by(Alert.next_check_at.asc().nullsfirst())
            .limit(limit)
        )
        return list(result.scalars().all())
