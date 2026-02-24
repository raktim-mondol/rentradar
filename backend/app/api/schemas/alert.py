"""
Alert related schemas.
"""
import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.alert import AlertFrequency, AlertStatus, AlertType


class AlertBase(BaseModel):
    """Base alert schema."""

    name: str = Field(..., min_length=1, max_length=255)
    alert_type: AlertType = AlertType.NEW_LISTING
    status: AlertStatus = AlertStatus.ACTIVE


class AlertCreate(AlertBase):
    """Alert creation schema."""

    # Location filters
    suburbs: Optional[list[str]] = None
    states: Optional[list[str]] = None
    postcodes: Optional[list[str]] = None
    radius_km: Optional[float] = None
    center_latitude: Optional[float] = None
    center_longitude: Optional[float] = None

    # Property filters
    property_types: Optional[list[str]] = None
    min_bedrooms: Optional[int] = None
    max_bedrooms: Optional[int] = None
    min_bathrooms: Optional[int] = None
    max_bathrooms: Optional[int] = None
    min_price: Optional[int] = None
    max_price: Optional[int] = None
    min_land_size: Optional[int] = None
    max_land_size: Optional[int] = None

    # Alert conditions
    price_drop_threshold: Optional[float] = None
    rent_increase_threshold: Optional[float] = None
    yield_threshold: Optional[float] = None

    # Notification settings
    frequency: AlertFrequency = AlertFrequency.IMMEDIATE
    email_notification: bool = True
    sms_notification: bool = False
    push_notification: bool = True
    max_results_per_notification: int = 20

    # Optional expiration
    expires_at: Optional[datetime] = None


class AlertUpdate(BaseModel):
    """Alert update schema."""

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    status: Optional[AlertStatus] = None

    # Location filters
    suburbs: Optional[list[str]] = None
    states: Optional[list[str]] = None
    postcodes: Optional[list[str]] = None
    radius_km: Optional[float] = None
    center_latitude: Optional[float] = None
    center_longitude: Optional[float] = None

    # Property filters
    property_types: Optional[list[str]] = None
    min_bedrooms: Optional[int] = None
    max_bedrooms: Optional[int] = None
    min_bathrooms: Optional[int] = None
    max_bathrooms: Optional[int] = None
    min_price: Optional[int] = None
    max_price: Optional[int] = None
    min_land_size: Optional[int] = None
    max_land_size: Optional[int] = None

    # Alert conditions
    price_drop_threshold: Optional[float] = None
    rent_increase_threshold: Optional[float] = None
    yield_threshold: Optional[float] = None

    # Notification settings
    frequency: Optional[AlertFrequency] = None
    email_notification: Optional[bool] = None
    sms_notification: Optional[bool] = None
    push_notification: Optional[bool] = None
    max_results_per_notification: Optional[int] = None
    expires_at: Optional[datetime] = None


class AlertResponse(AlertBase):
    """Alert response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    suburbs: Optional[list[str]] = None
    states: Optional[list[str]] = None
    postcodes: Optional[list[str]] = None
    radius_km: Optional[float] = None
    center_latitude: Optional[float] = None
    center_longitude: Optional[float] = None
    property_types: Optional[list[str]] = None
    min_bedrooms: Optional[int] = None
    max_bedrooms: Optional[int] = None
    min_bathrooms: Optional[int] = None
    max_bathrooms: Optional[int] = None
    min_price: Optional[int] = None
    max_price: Optional[int] = None
    min_land_size: Optional[int] = None
    max_land_size: Optional[int] = None
    price_drop_threshold: Optional[float] = None
    rent_increase_threshold: Optional[float] = None
    yield_threshold: Optional[float] = None
    frequency: AlertFrequency
    email_notification: bool
    sms_notification: bool
    push_notification: bool
    max_results_per_notification: int
    last_triggered_at: Optional[datetime] = None
    next_check_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, alert_model: Any) -> "AlertResponse":
        """Create response from database model."""
        return cls.model_validate(alert_model)


class AlertTriggerResponse(BaseModel):
    """Alert trigger response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    alert_id: uuid.UUID
    trigger_data: dict
    matched_properties: int
    notification_sent: bool
    triggered_at: datetime
