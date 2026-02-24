"""
Vacancy rate data model.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Float, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base


class VacancyRate(Base):
    """Vacancy rate data for suburbs and regions."""

    __tablename__ = "vacancy_rates"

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

    # Vacancy rate (percentage)
    vacancy_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Change from previous period
    change_pp: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # Percentage points

    # Trend
    trend: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # rising, falling, stable

    # Supply metrics
    total_rental_stock: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    vacant_properties: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Data source
    data_source: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )

    def __repr__(self) -> str:
        return f"<VacancyRate suburb_id={self.suburb_id} rate={self.vacancy_rate}%>"
