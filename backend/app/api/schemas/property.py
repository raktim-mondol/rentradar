"""
Property related schemas.
"""
import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.property import PropertyStatus, PropertyType


class PropertyBase(BaseModel):
    """Base property schema."""

    title: Optional[str] = None
    description: Optional[str] = None
    property_type: PropertyType = PropertyType.OTHER
    status: PropertyStatus = PropertyStatus.UNKNOWN


class PropertyCreate(PropertyBase):
    """Property creation schema."""

    address_line1: str
    address_line2: Optional[str] = None
    suburb: str
    state: str
    postcode: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    price: Optional[int] = None
    price_display: Optional[str] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    parking_spaces: Optional[int] = None
    land_size_sqm: Optional[float] = None
    building_size_sqm: Optional[float] = None
    year_built: Optional[int] = None
    features: Optional[dict] = None
    is_furnished: bool = False
    is_pet_friendly: bool = False
    available_from: Optional[datetime] = None
    lease_duration_months: Optional[int] = None
    agent_name: Optional[str] = None
    agent_email: Optional[str] = None
    agent_phone: Optional[str] = None
    agency_name: Optional[str] = None
    listing_url: Optional[str] = None
    original_image_url: Optional[str] = None


class PropertyUpdate(BaseModel):
    """Property update schema."""

    title: Optional[str] = None
    description: Optional[str] = None
    property_type: Optional[PropertyType] = None
    status: Optional[PropertyStatus] = None
    price: Optional[int] = None
    price_display: Optional[str] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    parking_spaces: Optional[int] = None
    is_furnished: Optional[bool] = None
    is_pet_friendly: Optional[bool] = None
    available_from: Optional[datetime] = None
    is_tracked: Optional[bool] = None


class PropertyResponse(PropertyBase):
    """Property response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    external_id: Optional[str] = None
    source: Optional[str] = None
    address_line1: str
    address_line2: Optional[str] = None
    suburb: str
    state: str
    postcode: str
    country: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    price: Optional[int] = None
    price_display: Optional[str] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    parking_spaces: Optional[int] = None
    land_size_sqm: Optional[float] = None
    building_size_sqm: Optional[float] = None
    year_built: Optional[int] = None
    features: Optional[dict] = None
    is_furnished: bool
    is_pet_friendly: bool
    available_from: Optional[datetime] = None
    lease_duration_months: Optional[int] = None
    agent_name: Optional[str] = None
    agent_email: Optional[str] = None
    agent_phone: Optional[str] = None
    agency_name: Optional[str] = None
    listing_url: Optional[str] = None
    original_image_url: Optional[str] = None
    is_tracked: bool
    last_price_change_at: Optional[datetime] = None
    scraped_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, property_model: Any) -> "PropertyResponse":
        """Create response from database model."""
        return cls.model_validate(property_model)


class PropertyImageResponse(BaseModel):
    """Property image response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    property_id: uuid.UUID
    url: str
    thumbnail_url: Optional[str] = None
    caption: Optional[str] = None
    position: int
    is_primary: bool
    created_at: datetime


class PropertySearchQuery(BaseModel):
    """Property search query schema."""

    query: Optional[str] = None
    suburb: Optional[str] = None
    state: Optional[str] = None
    postcode: Optional[str] = None
    property_types: Optional[list[PropertyType]] = None
    min_bedrooms: Optional[int] = None
    max_bedrooms: Optional[int] = None
    min_bathrooms: Optional[int] = None
    max_bathrooms: Optional[int] = None
    min_price: Optional[int] = None
    max_price: Optional[int] = None
    is_furnished: Optional[bool] = None
    is_pet_friendly: Optional[bool] = None
    status: Optional[PropertyStatus] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    radius_km: Optional[float] = None
