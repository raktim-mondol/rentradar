"""
Property related models.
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


class PropertyType(str, Enum):
    """Property type enumeration."""

    HOUSE = "house"
    APARTMENT = "apartment"
    TOWNHOUSE = "townhouse"
    STUDIO = "studio"
    UNIT = "unit"
    VILLA = "villa"
    DUPLEX = "duplex"
    TERRACE = "terrace"
    SEMI_DETACHED = "semi_detached"
    LAND = "land"
    RURAL = "rural"
    COMMERCIAL = "commercial"
    OTHER = "other"


class PropertyStatus(str, Enum):
    """Property status enumeration."""

    FOR_RENT = "for_rent"
    RENTED = "rented"
    FOR_SALE = "for_sale"
    SOLD = "sold"
    OFF_MARKET = "off_market"
    UNKNOWN = "unknown"


class Property(Base):
    """Property listing model."""

    __tablename__ = "properties"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # External IDs
    external_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    source: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # domain, realestate, etc.

    # Basic info
    title: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    property_type: Mapped[PropertyType] = mapped_column(
        Enum(PropertyType), default=PropertyType.OTHER, nullable=False
    )
    status: Mapped[PropertyStatus] = mapped_column(
        Enum(PropertyStatus), default=PropertyStatus.UNKNOWN, nullable=False
    )

    # Address
    address_line1: Mapped[str] = mapped_column(String(255), nullable=False)
    address_line2: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    suburb: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(10), nullable=False)  # NSW, VIC, QLD, etc.
    postcode: Mapped[str] = mapped_column(String(10), nullable=False)
    country: Mapped[str] = mapped_column(String(10), default="AU", nullable=False)

    # Coordinates
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Pricing
    price: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # Weekly rent or sale price
    price_display: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Property details
    bedrooms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    bathrooms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    parking_spaces: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    land_size_sqm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    building_size_sqm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    year_built: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Features
    features: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    is_furnished: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_pet_friendly: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Availability
    available_from: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    lease_duration_months: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Agent info
    agent_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    agent_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    agent_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    agency_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # URLs
    listing_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    original_image_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    # Tracking
    is_tracked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_price_change_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Metadata
    scraped_at: Mapped[Optional[datetime]] = mapped_column(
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

    # Relationships
    images: Mapped[list["PropertyImage"]] = relationship(
        "PropertyImage", back_populates="property", cascade="all, delete-orphan"
    )
    user: Mapped[Optional["User"]] = relationship("User", back_populates="properties")

    def __repr__(self) -> str:
        return f"<Property {self.address_line1}, {self.suburb}>"

    @property
    def full_address(self) -> str:
        """Get full address string."""
        parts = [self.address_line1, self.suburb, self.state, self.postcode]
        return ", ".join(p for p in parts if p)


class PropertyImage(Base):
    """Property images model."""

    __tablename__ = "property_images"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    property_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
    )

    url: Mapped[str] = mapped_column(String(1000), nullable=False)
    thumbnail_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    caption: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationship
    property: Mapped["Property"] = relationship("Property", back_populates="images")

    def __repr__(self) -> str:
        return f"<PropertyImage property_id={self.property_id}>"
