"""
Investor watchlist model.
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


class WatchlistEntryType(str, Enum):
    """Type of watchlist entry."""

    PROPERTY = "property"
    SUBURB = "suburb"
    REGION = "region"


class InvestmentGoal(str, Enum):
    """Investment goal types."""

    CASH_FLOW = "cash_flow"
    CAPITAL_GROWTH = "capital_growth"
    BALANCED = "balanced"
    DEVELOPMENT = "development"


class InvestorWatchlist(Base):
    """Investor watchlist for tracking properties and suburbs."""

    __tablename__ = "investor_watchlists"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Entry info
    entry_type: Mapped[WatchlistEntryType] = mapped_column(
        Enum(WatchlistEntryType), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    # Reference to property or suburb
    property_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID, nullable=True)
    suburb_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID, nullable=True)

    # Investment criteria
    target_yield: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    target_growth: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_price: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    investment_goal: Mapped[Optional[InvestmentGoal]] = mapped_column(
        Enum(InvestmentGoal), nullable=True
    )

    # Notes and tags
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tags: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)

    # Priority
    priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Alerts
    price_alert_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    yield_alert_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Tracking
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        func.now(), nullable=False
    )

    # Relationship
    user: Mapped["User"] = relationship("User", back_populates="watchlist")

    def __repr__(self) -> str:
        return f"<InvestorWatchlist {self.name}>"
