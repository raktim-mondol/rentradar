"""
Alert related models.
"""
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models import Base

if TYPE_CHECKING:
    from app.models.user import User


class AlertType(str, Enum):
    """Alert type enumeration."""

    PRICE_DROP = "price_drop"
    NEW_LISTING = "new_listing"
    RENT_INCREASE = "rent_increase"
    VACANCY_RATE_CHANGE = "vacancy_rate_change"
    YIELD_CHANGE = "yield_change"
    MARKET_TREND = "market_trend"
    SUBURB_UPDATE = "suburb_update"


class AlertStatus(str, Enum):
    """Alert status enumeration."""

    ACTIVE = "active"
    PAUSED = "paused"
    TRIGGERED = "triggered"
    EXPIRED = "expired"


class AlertFrequency(str, Enum):
    """Alert frequency enumeration."""

    IMMEDIATE = "immediate"
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"


class Alert(Base):
    """User alert model for property monitoring."""

    __tablename__ = "alerts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    alert_type: Mapped[AlertType] = mapped_column(
        Enum(AlertType), default=AlertType.NEW_LISTING, nullable=False
    )
    status: Mapped[AlertStatus] = mapped_column(
        Enum(AlertStatus), default=AlertStatus.ACTIVE, nullable=False
    )

    # Location filters
    suburbs: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)  # List of suburb names
    states: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)  # List of states
    postcodes: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)  # List of postcodes
    radius_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    center_latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    center_longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Property filters
    property_types: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    min_bedrooms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_bedrooms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    min_bathrooms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_bathrooms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    min_price: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_price: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    min_land_size: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_land_size: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Alert conditions
    price_drop_threshold: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )  # Percentage
    rent_increase_threshold: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )  # Percentage
    yield_threshold: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )  # Percentage

    # Notification settings
    frequency: Mapped[AlertFrequency] = mapped_column(
        Enum(AlertFrequency), default=AlertFrequency.IMMEDIATE, nullable=False
    )
    email_notification: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sms_notification: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    push_notification: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Limits
    max_results_per_notification: Mapped[int] = mapped_column(Integer, default=20, nullable=False)

    # Timestamps
    last_triggered_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    next_check_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationship
    user: Mapped["User"] = relationship("User", back_populates="alerts")

    def __repr__(self) -> str:
        return f"<Alert {self.name}>"


class AlertTrigger(Base):
    """Alert trigger history model."""

    __tablename__ = "alert_triggers"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    alert_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("alerts.id", ondelete="CASCADE"),
        nullable=False,
    )

    trigger_data: Mapped[dict] = mapped_column(JSONB, nullable=False)
    matched_properties: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notification_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    triggered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    def __repr__(self) -> str:
        return f"<AlertTrigger alert_id={self.alert_id} count={self.matched_properties}>"
