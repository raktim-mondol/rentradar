"""
ETL Job Scheduler.

Manages scheduled ETL jobs using APScheduler with proper error handling,
job monitoring, and execution tracking.
"""
import asyncio
import logging
import signal
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Awaitable, Callable, Dict, List, Optional

from apscheduler.asyncio import AsyncIOScheduler
from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED, EVENT_JOB_MISSED
from apscheduler.jobstores.memory import MemoryJobStore
from apscheduler.executors.asyncio import AsyncIOExecutor
from pydantic import BaseModel

from etl.config import etl_config
from etl.monitoring import ETLLogger, JobStatus, JobExecution, etl_metrics

logger = logging.getLogger(__name__)


class JobType(str, Enum):
    """Types of ETL jobs."""

    RENTAL_LISTINGS = "rental_listings"
    SUBURB_DATA = "suburb_data"
    VACANCY_RATES = "vacancy_rates"
    DEMOGRAPHIC_DATA = "demographic_data"
    HISTORICAL_SYNC = "historical_sync"
    CLEANUP = "cleanup"


class JobPriority(str, Enum):
    """Job priority levels."""

    CRITICAL = "critical"
    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"


@dataclass
class JobConfig:
    """Configuration for an ETL job."""

    job_id: str
    job_name: str
    job_type: JobType
    func: Callable[[], Awaitable[Any]]
    enabled: bool = True
    cron_expression: Optional[str] = None
    interval_seconds: Optional[int] = None
    interval_minutes: Optional[int] = None
    timezone: str = "Australia/Sydney"
    priority: JobPriority = JobPriority.NORMAL
    timeout_seconds: int = 3600
    max_retries: int = 3
    retry_delay_seconds: int = 60
    sources: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=defaultdict(dict))

    def __post_init__(self):
        """Convert string job_type to enum if needed."""
        if isinstance(self.job_type, str):
            self.job_type = JobType(self.job_type)
        if isinstance(self.priority, str):
            self.priority = JobPriority(self.priority)

    @property
    def trigger_args(self) -> Dict[str, Any]:
        """Get trigger arguments for APScheduler."""
        if self.cron_expression:
            return {"trigger": "cron", **self._parse_cron(self.cron_expression)}
        elif self.interval_seconds:
            return {"trigger": "interval", "seconds": self.interval_seconds}
        elif self.interval_minutes:
            return {"trigger": "interval", "minutes": self.interval_minutes}
        else:
            return {"trigger": "interval", "minutes": 60}  # Default hourly

    def _parse_cron(self, cron_expr: str) -> Dict[str, Any]:
        """Parse cron expression into trigger args."""
        # Simple cron parser for standard expressions
        parts = cron_expr.split()
        if len(parts) == 5:
            return {
                "minute": parts[0],
                "hour": parts[1],
                "day": parts[2],
                "month": parts[3],
                "day_of_week": parts[4],
            }
        return {}


class ETLScheduler:
    """
    ETL Job Scheduler using APScheduler.

    Manages scheduled data ingestion jobs with:
    - Multiple trigger types (cron, interval)
    - Job monitoring and metrics
    - Error handling and retry logic
    - Graceful shutdown
    - Job dependencies
    """

    def __init__(self):
        """Initialize the ETL scheduler."""
        self.logger = ETLLogger("scheduler")
        self.jobs: Dict[str, JobConfig] = {}

        # Configure APScheduler
        jobstores = {
            "default": MemoryJobStore(),
        }
        executors = {
            "default": AsyncIOExecutor(max_workers=etl_config.max_concurrent_jobs),
        }

        job_defaults = {
            "coalesce": True,
            "max_instances": 1,
            "misfire_grace_time": 300,  # 5 minutes
        }

        self.scheduler = AsyncIOScheduler(
            jobstores=jobstores,
            executors=executors,
            job_defaults=job_defaults,
            timezone="Australia/Sydney",
        )

        # Add event listeners
        self.scheduler.add_listener(
            self._on_job_executed,
            EVENT_JOB_EXECUTED,
        )
        self.scheduler.add_listener(
            self._on_job_error,
            EVENT_JOB_ERROR | EVENT_JOB_MISSED,
        )

        # Setup signal handlers for graceful shutdown
        self._setup_signal_handlers()

        self._is_running = False
        self._running_jobs: Dict[str, datetime] = {}

    def add_job(self, job_config: JobConfig) -> None:
        """
        Add a job to the scheduler.

        Args:
            job_config: Job configuration
        """
        if job_config.job_id in self.jobs:
            self.logger.warning(f"Job {job_config.job_id} already exists, replacing")

        self.jobs[job_config.job_id] = job_config

        if job_config.enabled:
            trigger_args = job_config.trigger_args
            self.scheduler.add_job(
                self._run_job_wrapper,
                id=job_config.job_id,
                name=job_config.job_name,
                **trigger_args,
                kwargs={"job_id": job_config.job_id},
            )

            self.logger.info(
                f"Added job '{job_config.job_name}' ({job_config.job_id}) "
                f"with trigger: {trigger_args}"
            )
        else:
            self.logger.info(f"Job '{job_config.job_name}' is disabled, not scheduling")

    def remove_job(self, job_id: str) -> None:
        """
        Remove a job from the scheduler.

        Args:
            job_id: Job ID to remove
        """
        if job_id in self.jobs:
            del self.jobs[job_id]

        try:
            self.scheduler.remove_job(job_id)
            self.logger.info(f"Removed job: {job_id}")
        except Exception as e:
            self.logger.warning(f"Failed to remove job {job_id}: {e}")

    async def _run_job_wrapper(self, job_id: str) -> None:
        """
        Wrapper for job execution with monitoring.

        Args:
            job_id: Job ID to execute
        """
        job_config = self.jobs.get(job_id)
        if not job_config:
            self.logger.error(f"Job config not found: {job_id}")
            return

        # Track running job
        self._running_jobs[job_id] = datetime.now()

        # Create unique execution ID
        execution_id = f"{job_id}_{uuid.uuid4().hex[:8]}"
        source = job_config.sources[0] if job_config.sources else "etl"

        # Record start
        await etl_metrics.record_job_start(
            job_id=execution_id,
            job_name=job_config.job_name,
            source=source,
            metadata=job_config.metadata,
        )

        self.logger.info(
            f"Starting job: {job_config.job_name} ({execution_id})",
            context={"job_id": job_id, "execution_id": execution_id},
        )

        try:
            # Run the job with timeout
            result = await asyncio.wait_for(
                self._run_job_with_retry(job_config),
                timeout=job_config.timeout_seconds,
            )

            # Record completion
            records_processed = getattr(result, "records_processed", 0) if result else 0
            records_succeeded = getattr(result, "records_succeeded", 0) if result else 0
            records_failed = getattr(result, "records_failed", 0) if result else 0

            await etl_metrics.record_job_complete(
                job_id=execution_id,
                records_processed=records_processed,
                records_succeeded=records_succeeded,
                records_failed=records_failed,
            )

            self.logger.info(
                f"Completed job: {job_config.job_name} ({execution_id})",
                context={
                    "records_processed": records_processed,
                    "records_succeeded": records_succeeded,
                    "records_failed": records_failed,
                },
            )

        except asyncio.TimeoutError:
            error_msg = f"Job timed out after {job_config.timeout_seconds}s"
            await etl_metrics.record_job_failed(execution_id, error_msg)
            self.logger.error(f"Job timeout: {job_config.job_name} - {error_msg}")

        except Exception as e:
            error_msg = f"Job failed: {str(e)}"
            await etl_metrics.record_job_failed(execution_id, error_msg, e)
            self.logger.error(
                f"Job error: {job_config.job_name} - {error_msg}",
                exc_info=e,
            )

        finally:
            # Remove from running jobs
            self._running_jobs.pop(job_id, None)

    async def _run_job_with_retry(self, job_config: JobConfig) -> Any:
        """
        Run a job with retry logic.

        Args:
            job_config: Job configuration

        Returns:
            Job result
        """
        last_exception = None

        for attempt in range(job_config.max_retries + 1):
            try:
                return await job_config.func()

            except Exception as e:
                last_exception = e

                if attempt < job_config.max_retries:
                    retry_delay = job_config.retry_delay_seconds * (2 ** attempt)
                    self.logger.warning(
                        f"Job attempt {attempt + 1} failed: {e}. "
                        f"Retrying in {retry_delay}s"
                    )
                    await asyncio.sleep(retry_delay)
                else:
                    self.logger.error(
                        f"All {job_config.max_retries + 1} attempts failed for "
                        f"{job_config.job_name}"
                    )

        raise last_exception

    def _on_job_executed(self, event) -> None:
        """Handle job execution event."""
        job_id = event.job_id
        retval = event.retval
        exception = event.exception

        if exception:
            self.logger.error(f"Job {job_id} raised exception: {exception}")
        else:
            self.logger.debug(f"Job {job_id} completed successfully")

    def _on_job_error(self, event) -> None:
        """Handle job error event."""
        job_id = event.job_id
        exception = event.exception

        if event.code == EVENT_JOB_MISSED:
            self.logger.warning(f"Job {job_id} was missed")
        else:
            self.logger.error(f"Job {job_id} error: {exception}")

    def start(self) -> None:
        """Start the scheduler."""
        if self._is_running:
            self.logger.warning("Scheduler is already running")
            return

        self.scheduler.start()
        self._is_running = True
        self.logger.info("ETL Scheduler started")

    def stop(self, wait: bool = True) -> None:
        """
        Stop the scheduler.

        Args:
            wait: Whether to wait for running jobs to complete
        """
        if not self._is_running:
            return

        self.logger.info("Stopping ETL Scheduler...")
        self.scheduler.shutdown(wait=wait)
        self._is_running = False
        self.logger.info("ETL Scheduler stopped")

    def pause_job(self, job_id: str) -> None:
        """Pause a specific job."""
        try:
            job = self.scheduler.get_job(job_id)
            if job:
                job.pause()
                self.logger.info(f"Paused job: {job_id}")
        except Exception as e:
            self.logger.error(f"Failed to pause job {job_id}: {e}")

    def resume_job(self, job_id: str) -> None:
        """Resume a paused job."""
        try:
            job = self.scheduler.get_job(job_id)
            if job:
                job.resume()
                self.logger.info(f"Resumed job: {job_id}")
        except Exception as e:
            self.logger.error(f"Failed to resume job {job_id}: {e}")

    def get_job_status(self, job_id: str) -> Dict[str, Any]:
        """Get status of a specific job."""
        job_config = self.jobs.get(job_id)
        if not job_config:
            return {"error": "Job not found"}

        job = self.scheduler.get_job(job_id)
        is_running = job_id in self._running_jobs

        return {
            "job_id": job_id,
            "job_name": job_config.job_name,
            "job_type": job_config.job_type.value,
            "enabled": job_config.enabled,
            "next_run_time": job.next_run_time.isoformat() if job else None,
            "is_running": is_running,
            "started_at": self._running_jobs.get(job_id).isoformat() if is_running else None,
        }

    def get_all_jobs_status(self) -> List[Dict[str, Any]]:
        """Get status of all jobs."""
        return [
            self.get_job_status(job_id)
            for job_id in self.jobs.keys()
        ]

    def run_job_now(self, job_id: str) -> None:
        """
        Trigger a job to run immediately.

        Args:
            job_id: Job ID to run
        """
        job = self.scheduler.get_job(job_id)
        if job:
            job.modify(next_run_time=datetime.now())
            self.logger.info(f"Triggered immediate run for job: {job_id}")
        else:
            self.logger.error(f"Job not found: {job_id}")

    def _setup_signal_handlers(self) -> None:
        """Setup signal handlers for graceful shutdown."""
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def _signal_handler(self, signum, frame) -> None:
        """Handle shutdown signals."""
        self.logger.info(f"Received signal {signum}, shutting down...")
        self.stop(wait=True)


# Global scheduler instance
etl_scheduler = ETLScheduler()


def get_scheduler() -> ETLScheduler:
    """Get the global ETL scheduler instance."""
    return etl_scheduler


async def initialize_jobs() -> None:
    """
    Initialize and register all ETL jobs.

    This function is called on application startup to register
    all scheduled ETL jobs with the scheduler.
    """
    from .rental_listings_job import RentalListingsJob
    from .suburb_data_job import SuburbDataJob
    from .vacancy_rate_job import VacancyRateJob
    from .demographic_data_job import DemographicDataJob

    scheduler = get_scheduler()

    # Rental listings job - runs every 15 minutes
    scheduler.add_job(
        JobConfig(
            job_id="rental_listings",
            job_name="Rental Listings Ingestion",
            job_type=JobType.RENTAL_LISTINGS,
            func=RentalListingsJob().run,
            interval_minutes=15,
            priority=JobPriority.HIGH,
            sources=["domain", "realestate"],
        )
    )

    # Suburb data job - runs every hour
    scheduler.add_job(
        JobConfig(
            job_id="suburb_data",
            job_name="Suburb Data Ingestion",
            job_type=JobType.SUBURB_DATA,
            func=SuburbDataJob().run,
            interval_minutes=60,
            priority=JobPriority.NORMAL,
            sources=["domain", "realestate"],
        )
    )

    # Vacancy rate job - runs every 6 hours
    scheduler.add_job(
        JobConfig(
            job_id="vacancy_rates",
            job_name="Vacancy Rate Ingestion",
            job_type=JobType.VACANCY_RATES,
            func=VacancyRateJob().run,
            interval_minutes=360,
            priority=JobPriority.NORMAL,
            sources=["domain", "realestate"],
        )
    )

    # Demographic data job - runs daily
    scheduler.add_job(
        JobConfig(
            job_id="demographic_data",
            job_name="Demographic Data Ingestion",
            job_type=JobType.DEMOGRAPHIC_DATA,
            func=DemographicDataJob().run,
            cron_expression="0 2 * * *",  # 2 AM daily
            priority=JobPriority.LOW,
            sources=["abs"],
        )
    )

    logger.info(f"Initialized {len(scheduler.jobs)} ETL jobs")
