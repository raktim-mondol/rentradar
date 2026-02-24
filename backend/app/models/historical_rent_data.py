"""
Historical rent data model.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Float, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base


class HistoricalRentData(Base):
    """Historical rental price data."""

    __tablename__ = "historical_rent_data"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    suburb_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("suburbs.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Period
    period_year: Mapped[int] = mapped_column(Integer, nullable=False)
    period_month: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Median rent (weekly)
    median_rent_all: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    median_rent_house: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    median_rent_unit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Rent percentiles
    rent_p25: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rent_p50: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rent_p75: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Change from previous period
    change_dollars: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    change_percent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Number of listings
    listing_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Data source
    data_source: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )

    def __repr__(self) -> str:
        return f"<HistoricalRentData suburb_id={self.suburb_id} {self.period_year}-{self.period_month}>"
