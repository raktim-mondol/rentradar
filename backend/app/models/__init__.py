"""
Database models for RentRadar.

All models use SQLAlchemy 2.0 with async support.
"""
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all models."""

    pass


# Import models after Base is defined
from app.models.alert import Alert  # noqa: E402
from app.models.api_key import APIKey  # noqa: E402
from app.models.appraisal import AutomatedAppraisal  # noqa: E402
from app.models.billing_event import BillingEvent  # noqa: E402
from app.models.forecast import RentForecast  # noqa: E402
from app.models.historical_rent_data import HistoricalRentData  # noqa: E402
from app.models.investor_watchlist import InvestorWatchlist  # noqa: E402
from app.models.property import Property, PropertyImage  # noqa: E402
from app.models.suburb import Suburb, SuburbStats  # noqa: E402
from app.models.subscription import Subscription, SubscriptionPlan  # noqa: E402
from app.models.user import User, UserPreference  # noqa: E402
from app.models.vacancy_rate import VacancyRate  # noqa: E402
from app.models.yield_data import RentalYieldData  # noqa: E402


__all__ = [
    "Base",
    "User",
    "UserPreference",
    "Property",
    "PropertyImage",
    "Alert",
    "Subscription",
    "SubscriptionPlan",
    "BillingEvent",
    "APIKey",
    "Suburb",
    "SuburbStats",
    "RentalYieldData",
    "VacancyRate",
    "HistoricalRentData",
    "RentForecast",
    "AutomatedAppraisal",
    "InvestorWatchlist",
]
