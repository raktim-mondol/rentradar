"""
Suburb and market data models.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Float, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base


class Suburb(Base):
    """Suburb model for location data."""

    __tablename__ = "suburbs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    # Location info
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    postcode: Mapped[str] = mapped_column(String(10), nullable=False)
    country: Mapped[str] = mapped_column(String(10), default="AU", nullable=False)

    # Coordinates
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Boundaries (GeoJSON)
    boundary_geojson: Mapped[Optional[str]] = mapped_column(nullable=True)

    # Region classifications
    region: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    lga: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # Local Government Area
    sa4: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # Statistical Area Level 4
    sa3: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # Statistical Area Level 3
    sa2: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # Statistical Area Level 2

    # Distance from CBD (in km)
    distance_from_cbd_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )

    def __repr__(self) -> str:
        return f"<Suburb {self.name}, {self.state} {self.postcode}>"


class SuburbStats(Base):
    """Suburb statistics and market data."""

    __tablename__ = "suburb_stats"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    suburb_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("suburbs.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Period (year-month)
    period_year: Mapped[int] = mapped_column(Integer, nullable=False)
    period_month: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Population
    population: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    households: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Rental metrics
    median_rent: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # Weekly
    median_rent_house: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    median_rent_unit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Sales metrics
    median_sale_price: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    median_sale_price_house: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    median_sale_price_unit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Yield
    gross_rental_yield: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Growth
    rental_growth_12m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # Percentage
    price_growth_12m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Inventory
    total_listings: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    days_on_market: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Affordability
    rent_to_income_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Score (0-100)
    market_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    affordability_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    growth_potential_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )

    def __repr__(self) -> str:
        return f"<SuburbStats suburb_id={self.suburb_id} {self.period_year}-{self.period_month}>"
