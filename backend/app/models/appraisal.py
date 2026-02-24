"""
Automated property appraisal model.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base


class AutomatedAppraisal(Base):
    """Automated property valuation/appraisal results."""

    __tablename__ = "automated_appraisals"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    # Property identifier (may not be in our properties table)
    external_property_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    property_type: Mapped[str] = mapped_column(String(50), nullable=False)

    # Address
    address_line1: Mapped[str] = mapped_column(String(255), nullable=False)
    suburb: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(10), nullable=False)
    postcode: Mapped[str] = mapped_column(String(10), nullable=False)

    # Valuation
    estimated_value: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    estimated_value_low: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    estimated_value_high: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Rental estimate
    estimated_weekly_rent: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    estimated_weekly_rent_low: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    estimated_weekly_rent_high: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Property details used for valuation
    bedrooms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    bathrooms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    parking_spaces: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    land_size_sqm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    building_size_sqm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    year_built: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Comps (comparable sales)
    comparable_sales: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)

    # Confidence and accuracy
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # 0-100
    accuracy_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Metrics
    price_per_sqm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    yield_estimate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Model info
    model_version: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    data_as_of_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Notes
    valuation_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    disclaimer: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )

    def __repr__(self) -> str:
        return f"<AutomatedAppraisal {self.address_line1}, {self.suburb}>"
