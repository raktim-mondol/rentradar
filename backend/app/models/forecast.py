"""
Rent forecast data model.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Float, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base


class RentForecast(Base):
    """Rent price forecast data."""

    __tablename__ = "rent_forecasts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    suburb_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("suburbs.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Forecast metadata
    forecast_date: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )
    forecast_horizon_months: Mapped[int] = mapped_column(Integer, nullable=False)

    # Current values (baseline)
    current_median_rent: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Forecasted values
    forecast_median_rent: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    forecast_lower_bound: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    forecast_upper_bound: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Expected change
    expected_change_dollars: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    expected_change_percent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Confidence
    confidence_level: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # 0-1

    # Forecast values by period
    forecast_values: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)

    # Model info
    model_version: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    model_accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Trend prediction
    predicted_trend: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )

    def __repr__(self) -> str:
        return f"<RentForecast suburb_id={self.suburb_id} horizon={self.forecast_horizon_months}m>"
