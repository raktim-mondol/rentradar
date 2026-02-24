"""
ETL Pipeline Configuration.

Central configuration for all ETL components including rate limits,
retry policies, batch sizes, and scheduling parameters.
"""
from dataclasses import dataclass, field
from datetime import time
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


@dataclass
class ScrapingConfig:
    """Configuration for a single scraping source."""

    api_key: str = ""
    api_url: str = ""
    enabled: bool = True
    requests_per_minute: int = 30
    requests_per_hour: int = 500
    max_retries: int = 3
    timeout_seconds: int = 30
    batch_size: int = 100
    concurrent_requests: int = 5


@dataclass
class SourceConfig:
    """Configuration for all data sources."""

    domain: ScrapingConfig = field(
        default_factory=lambda: ScrapingConfig(
            api_url="https://api.domain.com.au",
            requests_per_minute=50,
            requests_per_hour=1000,
        )
    )
    realestate: ScrapingConfig = field(
        default_factory=lambda: ScrapingConfig(
            api_url="https://api.realestate.com.au",
            requests_per_minute=50,
            requests_per_hour=1000,
        )
    )
    abs: ScrapingConfig = field(
        default_factory=lambda: ScrapingConfig(
            api_url="https://api.abs.gov.au",
            requests_per_minute=20,
            requests_per_hour=500,
        )
    )


@dataclass
class JobSchedule:
    """Schedule configuration for ETL jobs."""

    enabled: bool = True
    cron_expression: Optional[str] = None
    interval_minutes: Optional[int] = None
    run_at_time: Optional[time] = None
    timezone: str = "Australia/Sydney"
    max_run_time_minutes: int = 60
    retry_on_failure: bool = True
    max_retries: int = 3


@dataclass
class ETLJobConfig:
    """Configuration for individual ETL jobs."""

    rental_listings: JobSchedule = field(
        default_factory=lambda: JobSchedule(interval_minutes=15)
    )
    suburb_data: JobSchedule = field(
        default_factory=lambda: JobSchedule(interval_minutes=60)
    )
    vacancy_rates: JobSchedule = field(
        default_factory=lambda: JobSchedule(interval_minutes=360)  # 6 hours
    )
    demographic_data: JobSchedule = field(
        default_factory=lambda: JobSchedule(interval_minutes=1440)  # Daily
    )
    historical_sync: JobSchedule = field(
        default_factory=lambda: JobSchedule(interval_minutes=10080)  # Weekly
    )


@dataclass
class DataLoaderConfig:
    """Configuration for database loaders."""

    batch_size: int = 1000
    upsert_batch_size: int = 500
    max_parallel_loaders: int = 3
    use_copy_command: bool = True
    on_conflict: str = "update"  # 'update', 'ignore', or 'error'
    validate_before_load: bool = True
    dry_run: bool = False


@dataclass
class ValidationConfig:
    """Configuration for data validation."""

    strict_mode: bool = False
    max_validation_errors: int = 100
    skip_invalid_records: bool = True
    log_invalid_records: bool = True
    quarantine_invalid_records: bool = True


@dataclass
class MonitoringConfig:
    """Configuration for ETL monitoring and alerting."""

    enable_metrics: bool = True
    enable_logging: bool = True
    log_level: str = "INFO"
    metrics_retention_days: int = 30
    alert_on_failure: bool = True
    alert_on_stall: bool = True
    stall_threshold_minutes: int = 30
    webhook_url: Optional[str] = None


class ETLConfig:
    """
    Main ETL configuration class.

    Provides centralized access to all ETL configuration parameters.
    Loads values from environment variables and provides sensible defaults.
    """

    _instance: Optional["ETLConfig"] = None

    def __new__(cls) -> "ETLConfig":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, "_initialized"):
            return
        self._initialized = True
        self._load_from_env()

    def _load_from_env(self):
        """Load configuration from environment variables."""
        import os

        from app.core.config import settings

        # Source configurations
        self.sources = SourceConfig()
        self.sources.domain.api_key = settings.domain_api_key or os.getenv(
            "DOMAIN_API_KEY", ""
        )
        self.sources.realestate.api_key = settings.proptrack_api_key or os.getenv(
            "PROPTRACK_API_KEY", ""
        )
        self.sources.abs.api_key = settings.abs_api_key or os.getenv(
            "ABS_API_KEY", ""
        )

        # Job schedules
        self.jobs = ETLJobConfig()

        # Data loader configuration
        self.loader = DataLoaderConfig()

        # Validation configuration
        self.validation = ValidationConfig()

        # Monitoring configuration
        self.monitoring = MonitoringConfig()

        # ETL-specific settings
        self.etl_enabled = os.getenv("ETL_ENABLED", "true").lower() == "true"
        self.max_concurrent_jobs = int(os.getenv("ETL_MAX_CONCURRENT_JOBS", "3"))
        self.job_timeout_seconds = int(os.getenv("ETL_JOB_TIMEOUT_SECONDS", "3600"))
        self.temp_data_dir = os.getenv("ETL_TEMP_DIR", "/tmp/etl")
        self.quarantine_dir = os.getenv("ETL_QUARANTINE_DIR", "/tmp/etl/quarantine")

    def get_source_config(self, source: str) -> ScrapingConfig:
        """Get configuration for a specific data source."""
        source_map = {
            "domain": self.sources.domain,
            "realestate": self.sources.realestate,
            "real-estate": self.sources.realestate,
            "realestate.com.au": self.sources.realestate,
            "abs": self.sources.abs,
        }
        return source_map.get(source.lower(), self.sources.domain)

    def get_job_schedule(self, job_name: str) -> JobSchedule:
        """Get schedule configuration for a specific job."""
        job_map = {
            "rental_listings": self.jobs.rental_listings,
            "rental-listings": self.jobs.rental_listings,
            "listings": self.jobs.rental_listings,
            "suburb_data": self.jobs.suburb_data,
            "suburb-data": self.jobs.suburb_data,
            "suburbs": self.jobs.suburb_data,
            "vacancy_rates": self.jobs.vacancy_rates,
            "vacancy-rates": self.jobs.vacancy_rates,
            "vacancy": self.jobs.vacancy_rates,
            "demographic_data": self.jobs.demographic_data,
            "demographic-data": self.jobs.demographic_data,
            "demographics": self.jobs.demographic_data,
            "historical_sync": self.jobs.historical_sync,
            "historical-sync": self.jobs.historical_sync,
        }
        return job_map.get(job_name.lower(), self.jobs.rental_listings)


# Global ETL configuration instance
etl_config = ETLConfig()


class ETLSource(BaseModel):
    """Data source identifier and metadata."""

    id: str = Field(..., description="Unique source identifier")
    name: str = Field(..., description="Human-readable source name")
    type: str = Field(..., description="Source type: api, scrape, feed")
    url: str = Field(default="", description="Base URL for the source")
    enabled: bool = Field(default=True)
    priority: int = Field(default=0, description="Priority for execution order")
    tags: List[str] = Field(default_factory=list)
    metadata: Dict = Field(default_factory=dict)


class ETLJobMetadata(BaseModel):
    """Metadata for an ETL job execution."""

    job_id: str = Field(..., description="Unique execution identifier")
    job_name: str = Field(..., description="Job type name")
    source: str = Field(..., description="Data source identifier")
    started_at: str = Field(..., description="ISO timestamp of job start")
    completed_at: Optional[str] = Field(None, description="ISO timestamp of completion")
    status: str = Field(
        default="running",
        description="Job status: running, completed, failed, cancelled",
    )
    records_processed: int = Field(default=0)
    records_succeeded: int = Field(default=0)
    records_failed: int = Field(default=0)
    error_message: Optional[str] = Field(None)
    duration_seconds: Optional[float] = Field(None)
    metadata: Dict = Field(default_factory=dict)


class ETLBatchConfig(BaseModel):
    """Configuration for batch processing."""

    batch_size: int = Field(default=1000, ge=1, le=10000)
    max_memory_mb: int = Field(default=512, ge=128, le=4096)
    checkpoint_interval: int = Field(default=10000, ge=1000, le=100000)
    enable_checkpointing: bool = Field(default=True)


# Predefined data sources
ETL_SOURCES = {
    "domain": ETLSource(
        id="domain",
        name="Domain.com.au",
        type="api",
        url="https://api.domain.com.au",
        tags=["listings", "suburbs", "market-data"],
        priority=1,
    ),
    "realestate": ETLSource(
        id="realestate",
        name="RealEstate.com.au",
        type="api",
        url="https://api.realestate.com.au",
        tags=["listings", "market-data"],
        priority=2,
    ),
    "abs": ETLSource(
        id="abs",
        name="Australian Bureau of Statistics",
        type="api",
        url="https://api.abs.gov.au",
        tags=["demographics", "population", "economics"],
        priority=3,
    ),
}
