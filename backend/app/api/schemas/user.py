"""
User related schemas.
"""
import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.user import UserRole


class UserBase(BaseModel):
    """Base user schema."""

    email: EmailStr
    full_name: Optional[str] = None
    phone: Optional[str] = None


class UserCreate(UserBase):
    """User creation schema."""

    password: str = Field(..., min_length=8, max_length=100)


class UserUpdate(BaseModel):
    """User update schema."""

    full_name: Optional[str] = None
    phone: Optional[str] = None
    avatar_url: Optional[str] = None


class UserProfile(BaseModel):
    """User profile response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: Optional[str] = None
    phone: Optional[str] = None
    avatar_url: Optional[str] = None
    is_active: bool
    is_verified: bool
    is_superuser: bool
    role: UserRole
    created_at: datetime
    updated_at: datetime


class UserPreferenceBase(BaseModel):
    """Base user preference schema."""

    email_notifications: bool = True
    sms_notifications: bool = False
    push_notifications: bool = True
    marketing_emails: bool = False
    default_search_radius_km: int = 10
    default_property_types: Optional[str] = None
    default_min_price: Optional[int] = None
    default_max_price: Optional[int] = None
    currency: str = "AUD"
    measurement_system: str = "metric"
    alert_frequency: str = "immediate"
    max_alerts_per_day: int = 50


class UserPreferenceUpdate(BaseModel):
    """User preference update schema."""

    email_notifications: Optional[bool] = None
    sms_notifications: Optional[bool] = None
    push_notifications: Optional[bool] = None
    marketing_emails: Optional[bool] = None
    default_search_radius_km: Optional[int] = None
    default_property_types: Optional[str] = None
    default_min_price: Optional[int] = None
    default_max_price: Optional[int] = None
    currency: Optional[str] = None
    measurement_system: Optional[str] = None
    alert_frequency: Optional[str] = None
    max_alerts_per_day: Optional[int] = None


class UserPreferenceResponse(UserPreferenceBase):
    """User preference response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    custom_preferences: Optional[str] = None
    created_at: datetime
    updated_at: datetime
