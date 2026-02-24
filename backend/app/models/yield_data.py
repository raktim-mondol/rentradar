"""
Rental yield data model.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Float, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base


class RentalYieldData(Base):
    """Rental yield data for suburbs."""

    __tablename__ = "rental_yield_data"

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

    # Gross yields (percentage)
    gross_yield_all: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    gross_yield_house: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    gross_yield_unit: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Net yields (percentage)
    net_yield_all: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    net_yield_house: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    net_yield_unit: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Price to rent ratio
    price_to_rent_ratio_all: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    price_to_rent_ratio_house: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    price_to_rent_ratio_unit: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Rankings (within state)
    yield_rank_state: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    yield_rank_national: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Data source
    data_source: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )

    def __repr__(self) -> str:
        return f"<RentalYieldData suburb_id={self.suburb_id} {self.period_year}>"
