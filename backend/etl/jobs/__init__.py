"""
ETL Jobs Module.

Scheduled jobs for periodic data ingestion from various sources.
"""
from .scheduler import ETLScheduler, JobConfig
from .rental_listings_job import RentalListingsJob
from .suburb_data_job import SuburbDataJob
from .vacancy_rate_job import VacancyRateJob
from .demographic_data_job import DemographicDataJob

__all__ = [
    "ETLScheduler",
    "JobConfig",
    "RentalListingsJob",
    "SuburbDataJob",
    "VacancyRateJob",
    "DemographicDataJob",
]
