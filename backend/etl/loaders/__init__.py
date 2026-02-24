"""
Database Loaders for ETL Pipeline.

Handles efficient batch loading and upserting of transformed data
into the database.
"""
from .base import BaseLoader, LoadResult
from .listing_loader import ListingLoader
from .suburb_loader import SuburbLoader
from .vacancy_loader import VacancyRateLoader
from .stats_loader import SuburbStatsLoader

__all__ = [
    "BaseLoader",
    "LoadResult",
    "ListingLoader",
    "SuburbLoader",
    "VacancyRateLoader",
    "SuburbStatsLoader",
]
