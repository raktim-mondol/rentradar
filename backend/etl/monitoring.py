"""
ETL Monitoring and Logging Module.

Provides comprehensive monitoring, metrics collection, and structured logging
for the ETL pipeline. Includes health checks, performance metrics, and alerting.
"""
import asyncio
import json
import logging
import os
import sys
import traceback
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from etl.config import etl_config

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)


class LogLevel(str, Enum):
    """Log levels for ETL operations."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class JobStatus(str, Enum):
    """Status of ETL job execution."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


@dataclass
class Metric:
    """A single metric data point."""

    name: str
    value: float
    timestamp: datetime
    tags: Dict[str, str] = field(default_factory=dict)
    unit: Optional[str] = None

    def to_dict(self) -> Dict:
        """Convert metric to dictionary."""
        return {
            "name": self.name,
            "value": self.value,
            "timestamp": self.timestamp.isoformat(),
            "tags": self.tags,
            "unit": self.unit,
        }


@dataclass
class JobExecution:
    """Record of a job execution."""

    job_id: str
    job_name: str
    source: str
    status: JobStatus
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    records_processed: int = 0
    records_succeeded: int = 0
    records_failed: int = 0
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            "job_id": self.job_id,
            "job_name": self.job_name,
            "source": self.source,
            "status": self.status.value,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "duration_seconds": self.duration_seconds,
            "records_processed": self.records_processed,
            "records_succeeded": self.records_succeeded,
            "records_failed": self.records_failed,
            "error_message": self.error_message,
            "metadata": self.metadata,
        }


@dataclass
class HealthCheck:
    """Health check result."""

    component: str
    is_healthy: bool
    message: str
    timestamp: datetime = field(default_factory=datetime.now)
    response_time_ms: Optional[float] = None
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            "component": self.component,
            "is_healthy": self.is_healthy,
            "message": self.message,
            "timestamp": self.timestamp.isoformat(),
            "response_time_ms": self.response_time_ms,
            "details": self.details,
        }


class ETLLogger:
    """
    Structured logger for ETL operations.

    Provides context-aware logging with job tracking, structured output,
    and log file management.
    """

    def __init__(self, name: str, log_dir: Optional[str] = None):
        """
        Initialize ETL logger.

        Args:
            name: Logger name
            log_dir: Directory for log files
        """
        self.name = name
        self.logger = logging.getLogger(f"etl.{name}")
        self.log_dir = log_dir or etl_config.temp_data_dir

        # Create log directory if it doesn't exist
        if self.log_dir:
            Path(self.log_dir).mkdir(parents=True, exist_ok=True)

        # Add file handler if directory specified
        if self.log_dir and etl_config.monitoring.enable_logging:
            log_file = Path(self.log_dir) / f"etl_{name}_{datetime.now():%Y%m%d}.log"
            handler = logging.FileHandler(log_file)
            handler.setFormatter(
                logging.Formatter(
                    "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
                )
            )
            self.logger.addHandler(handler)

    def _format_message(
        self,
        message: str,
        context: Optional[Dict[str, Any]] = None,
        job_id: Optional[str] = None,
    ) -> str:
        """Format log message with context."""
        parts = [message]

        if job_id:
            parts.insert(0, f"[job:{job_id}]")

        if context:
            parts.append(f" | Context: {json.dumps(context)}")

        return " ".join(parts)

    def debug(
        self,
        message: str,
        context: Optional[Dict[str, Any]] = None,
        job_id: Optional[str] = None,
    ) -> None:
        """Log debug message."""
        self.logger.debug(self._format_message(message, context, job_id))

    def info(
        self,
        message: str,
        context: Optional[Dict[str, Any]] = None,
        job_id: Optional[str] = None,
    ) -> None:
        """Log info message."""
        self.logger.info(self._format_message(message, context, job_id))

    def warning(
        self,
        message: str,
        context: Optional[Dict[str, Any]] = None,
        job_id: Optional[str] = None,
    ) -> None:
        """Log warning message."""
        self.logger.warning(self._format_message(message, context, job_id))

    def error(
        self,
        message: str,
        context: Optional[Dict[str, Any]] = None,
        job_id: Optional[str] = None,
        exc_info: Optional[Exception] = None,
    ) -> None:
        """Log error message."""
        msg = self._format_message(message, context, job_id)
        if exc_info:
            self.logger.error(msg, exc_info=exc_info)
        else:
            self.logger.error(msg)

    def critical(
        self,
        message: str,
        context: Optional[Dict[str, Any]] = None,
        job_id: Optional[str] = None,
        exc_info: Optional[Exception] = None,
    ) -> None:
        """Log critical message."""
        msg = self._format_message(message, context, job_id)
        if exc_info:
            self.logger.critical(msg, exc_info=exc_info)
        else:
            self.logger.critical(msg)

    def log_progress(
        self,
        job_id: str,
        current: int,
        total: int,
        message: str = "Processing",
    ) -> None:
        """Log progress with percentage."""
        percentage = (current / total * 100) if total > 0 else 0
        self.info(
            f"{message}: {current}/{total} ({percentage:.1f}%)",
            job_id=job_id,
        )


class ETLMetrics:
    """
    Metrics collector for ETL operations.

    Tracks job executions, performance metrics, and provides
    querying capabilities for monitoring dashboards.
    """

    def __init__(self, retention_days: int = 30):
        """
        Initialize metrics collector.

        Args:
            retention_days: Days to retain metrics data
        """
        self.retention_days = retention_days
        self._jobs: Dict[str, JobExecution] = {}
        self._metrics: List[Metric] = []
        self._counters: Dict[str, float] = defaultdict(float)
        self._gauges: Dict[str, float] = {}
        self._lock = asyncio.Lock()

    async def record_job_start(
        self,
        job_id: str,
        job_name: str,
        source: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> JobExecution:
        """
        Record the start of a job execution.

        Args:
            job_id: Unique job identifier
            job_name: Name/type of job
            source: Data source
            metadata: Additional metadata

        Returns:
            JobExecution record
        """
        async with self._lock:
            execution = JobExecution(
                job_id=job_id,
                job_name=job_name,
                source=source,
                status=JobStatus.RUNNING,
                started_at=datetime.now(),
                metadata=metadata or {},
            )
            self._jobs[job_id] = execution
            return execution

    async def record_job_complete(
        self,
        job_id: str,
        records_processed: int = 0,
        records_succeeded: int = 0,
        records_failed: int = 0,
        error_message: Optional[str] = None,
    ) -> Optional[JobExecution]:
        """
        Record the completion of a job execution.

        Args:
            job_id: Unique job identifier
            records_processed: Total records processed
            records_succeeded: Successfully processed records
            records_failed: Failed records
            error_message: Error message if failed

        Returns:
            Updated JobExecution record or None if not found
        """
        async with self._lock:
            execution = self._jobs.get(job_id)
            if not execution:
                return None

            execution.completed_at = datetime.now()
            execution.duration_seconds = (
                execution.completed_at - execution.started_at
            ).total_seconds()
            execution.records_processed = records_processed
            execution.records_succeeded = records_succeeded
            execution.records_failed = records_failed
            execution.error_message = error_message

            if error_message:
                execution.status = JobStatus.FAILED
            else:
                execution.status = JobStatus.COMPLETED

            # Record metrics
            self._record_metric(
                "job.duration",
                execution.duration_seconds,
                tags={
                    "job_name": execution.job_name,
                    "source": execution.source,
                    "status": execution.status.value,
                },
                unit="seconds",
            )
            self._record_metric(
                "job.records_processed",
                records_processed,
                tags={"job_name": execution.job_name, "source": execution.source},
            )

            return execution

    async def record_job_failed(
        self,
        job_id: str,
        error_message: str,
        exception: Optional[Exception] = None,
    ) -> Optional[JobExecution]:
        """
        Record a failed job execution.

        Args:
            job_id: Unique job identifier
            error_message: Error message
            exception: Exception that caused failure

        Returns:
            Updated JobExecution record or None if not found
        """
        status = JobStatus.FAILED
        if exception:
            error_message = f"{error_message}: {str(exception)}"

        return await self.record_job_complete(
            job_id, error_message=error_message
        )

    def _record_metric(
        self,
        name: str,
        value: float,
        tags: Optional[Dict[str, str]] = None,
        unit: Optional[str] = None,
    ) -> None:
        """Record a metric."""
        metric = Metric(
            name=name,
            value=value,
            timestamp=datetime.now(),
            tags=tags or {},
            unit=unit,
        )
        self._metrics.append(metric)

        # Clean up old metrics
        cutoff = datetime.now() - timedelta(days=self.retention_days)
        self._metrics = [m for m in self._metrics if m.timestamp > cutoff]

    def increment_counter(
        self,
        name: str,
        value: float = 1.0,
        tags: Optional[Dict[str, str]] = None,
    ) -> None:
        """Increment a counter metric."""
        key = f"{name}_{json.dumps(tags or {}, sort_keys=True)}"
        self._counters[key] += value

    def set_gauge(
        self,
        name: str,
        value: float,
        tags: Optional[Dict[str, str]] = None,
    ) -> None:
        """Set a gauge metric."""
        key = f"{name}_{json.dumps(tags or {}, sort_keys=True)}"
        self._gauges[key] = value

    def get_counter(self, name: str, tags: Optional[Dict[str, str]] = None) -> float:
        """Get counter value."""
        key = f"{name}_{json.dumps(tags or {}, sort_keys=True)}"
        return self._counters.get(key, 0.0)

    def get_gauge(self, name: str, tags: Optional[Dict[str, str]] = None) -> Optional[float]:
        """Get gauge value."""
        key = f"{name}_{json.dumps(tags or {}, sort_keys=True)}"
        return self._gauges.get(key)

    async def get_job(self, job_id: str) -> Optional[JobExecution]:
        """Get job execution record."""
        return self._jobs.get(job_id)

    async def get_recent_jobs(
        self,
        limit: int = 100,
        job_name: Optional[str] = None,
        source: Optional[str] = None,
        status: Optional[JobStatus] = None,
    ) -> List[JobExecution]:
        """Get recent job executions."""
        jobs = list(self._jobs.values())

        # Filter by criteria
        if job_name:
            jobs = [j for j in jobs if j.job_name == job_name]
        if source:
            jobs = [j for j in jobs if j.source == source]
        if status:
            jobs = [j for j in jobs if j.status == status]

        # Sort by start time and limit
        jobs.sort(key=lambda j: j.started_at, reverse=True)
        return jobs[:limit]

    def get_metrics(
        self,
        name: Optional[str] = None,
        tags: Optional[Dict[str, str]] = None,
        since: Optional[datetime] = None,
    ) -> List[Metric]:
        """Get metrics matching criteria."""
        metrics = self._metrics

        if name:
            metrics = [m for m in metrics if m.name == name]
        if tags:
            metrics = [
                m
                for m in metrics
                if all(m.tags.get(k) == v for k, v in tags.items())
            ]
        if since:
            metrics = [m for m in metrics if m.timestamp >= since]

        return metrics

    def get_summary_stats(self) -> Dict[str, Any]:
        """Get summary statistics."""
        jobs = list(self._jobs.values())

        total_jobs = len(jobs)
        completed = len([j for j in jobs if j.status == JobStatus.COMPLETED])
        failed = len([j for j in jobs if j.status == JobStatus.FAILED])
        running = len([j for j in jobs if j.status == JobStatus.RUNNING])

        avg_duration = None
        if completed > 0:
            durations = [j.duration_seconds for j in jobs if j.duration_seconds]
            avg_duration = sum(durations) / len(durations) if durations else None

        total_records = sum(j.records_processed for j in jobs)

        return {
            "total_jobs": total_jobs,
            "completed_jobs": completed,
            "failed_jobs": failed,
            "running_jobs": running,
            "success_rate": (completed / total_jobs * 100) if total_jobs > 0 else 0,
            "average_duration_seconds": avg_duration,
            "total_records_processed": total_records,
            "metrics_count": len(self._metrics),
            "counters": dict(self._counters),
            "gauges": dict(self._gauges),
        }


class ETLHealthChecker:
    """
    Health checker for ETL system components.

    Monitors database connectivity, external API availability,
    and system resources.
    """

    def __init__(self, metrics: ETLMetrics):
        """
        Initialize health checker.

        Args:
            metrics: Metrics collector instance
        """
        self.metrics = metrics
        self.logger = ETLLogger("health_checker")
        self._last_checks: Dict[str, HealthCheck] = {}

    async def check_database(self) -> HealthCheck:
        """Check database connectivity."""
        start = datetime.now()
        try:
            async with AsyncSessionLocal() as session:
                await session.execute(text("SELECT 1"))
                await session.commit()

            response_time = (datetime.now() - start).total_seconds() * 1000

            check = HealthCheck(
                component="database",
                is_healthy=True,
                message="Database connection successful",
                response_time_ms=response_time,
            )
            self.logger.debug(f"Database health check: {response_time:.2f}ms")
            return check

        except Exception as e:
            response_time = (datetime.now() - start).total_seconds() * 1000
            self.logger.error(f"Database health check failed: {e}", exc_info=e)
            return HealthCheck(
                component="database",
                is_healthy=False,
                message=f"Database connection failed: {str(e)}",
                response_time_ms=response_time,
            )

    async def check_external_api(self, api_url: str) -> HealthCheck:
        """
        Check external API availability.

        Args:
            api_url: API URL to check

        Returns:
            HealthCheck result
        """
        start = datetime.now()
        try:
            import httpx

            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.head(api_url)

            response_time = (datetime.now() - start).total_seconds() * 1000

            is_healthy = response.status_code < 500

            return HealthCheck(
                component=f"external_api_{api_url}",
                is_healthy=is_healthy,
                message=f"API returned status {response.status_code}",
                response_time_ms=response_time,
                details={"status_code": response.status_code},
            )

        except Exception as e:
            response_time = (datetime.now() - start).total_seconds() * 1000
            return HealthCheck(
                component=f"external_api_{api_url}",
                is_healthy=False,
                message=f"API check failed: {str(e)}",
                response_time_ms=response_time,
            )

    async def check_disk_space(self, path: Optional[str] = None) -> HealthCheck:
        """Check available disk space."""
        path = path or etl_config.temp_data_dir

        try:
            import shutil

            usage = shutil.disk_usage(path)
            free_percent = (usage.free / usage.total) * 100

            is_healthy = free_percent > 10  # At least 10% free
            message = f"{free_percent:.1f}% free ({usage.free // (1024**3)}GB)"

            return HealthCheck(
                component="disk_space",
                is_healthy=is_healthy,
                message=message,
                details={
                    "total_gb": usage.total // (1024**3),
                    "used_gb": usage.used // (1024**3),
                    "free_gb": usage.free // (1024**3),
                    "free_percent": free_percent,
                },
            )

        except Exception as e:
            return HealthCheck(
                component="disk_space",
                is_healthy=False,
                message=f"Disk space check failed: {str(e)}",
            )

    async def check_memory_usage(self) -> HealthCheck:
        """Check memory usage."""
        try:
            import psutil

            process = psutil.Process()
            memory_info = process.memory_info()
            memory_percent = process.memory_percent()

            is_healthy = memory_percent < 80  # Less than 80% of system memory

            return HealthCheck(
                component="memory",
                is_healthy=is_healthy,
                message=f"{memory_percent:.1f}% memory used",
                details={
                    "rss_mb": memory_info.rss // (1024**2),
                    "vms_mb": memory_info.vms // (1024**2),
                    "percent": memory_percent,
                },
            )

        except Exception as e:
            return HealthCheck(
                component="memory",
                is_healthy=False,
                message=f"Memory check failed: {str(e)}",
            )

    async def run_all_checks(self) -> Dict[str, HealthCheck]:
        """Run all health checks."""
        checks = {}

        checks["database"] = await self.check_database()
        checks["disk_space"] = await self.check_disk_space()
        checks["memory"] = await self.check_memory_usage()

        # Check external APIs
        for source_name, source in etl_config.sources.__dict__.items():
            if hasattr(source, "api_url") and source.api_url:
                check = await self.check_external_api(source.api_url)
                checks[f"api_{source_name}"] = check

        self._last_checks = checks
        return checks

    def is_system_healthy(self) -> bool:
        """Check if all components are healthy."""
        return all(check.is_healthy for check in self._last_checks.values())


# Global instances
etl_metrics = ETLMetrics()
etl_health_checker = ETLHealthChecker(etl_metrics)


def get_logger(name: str) -> ETLLogger:
    """Get an ETL logger instance."""
    return ETLLogger(name)


def log_execution_time(job_name: str):
    """
    Decorator to log function execution time.

    Args:
        job_name: Name of the job for logging
    """

    def decorator(func: Callable) -> Callable:
        async def async_wrapper(*args, **kwargs):
            logger = get_logger(job_name)
            start = datetime.now()

            logger.info(f"Starting {job_name}")

            try:
                result = await func(*args, **kwargs)
                duration = (datetime.now() - start).total_seconds()
                logger.info(
                    f"Completed {job_name} in {duration:.2f}s",
                    context={"duration_seconds": duration},
                )
                return result

            except Exception as e:
                duration = (datetime.now() - start).total_seconds()
                logger.error(
                    f"Failed {job_name} after {duration:.2f}s: {e}",
                    exc_info=e,
                )
                raise

        def sync_wrapper(*args, **kwargs):
            logger = get_logger(job_name)
            start = datetime.now()

            logger.info(f"Starting {job_name}")

            try:
                result = func(*args, **kwargs)
                duration = (datetime.now() - start).total_seconds()
                logger.info(
                    f"Completed {job_name} in {duration:.2f}s",
                    context={"duration_seconds": duration},
                )
                return result

            except Exception as e:
                duration = (datetime.now() - start).total_seconds()
                logger.error(
                    f"Failed {job_name} after {duration:.2f}s: {e}",
                    exc_info=e,
                )
                raise

        import asyncio

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


class ValidationError(Exception):
    """Raised when data validation fails."""

    def __init__(self, message: str, field: Optional[str] = None, value: Any = None):
        self.message = message
        self.field = field
        self.value = value
        super().__init__(self.message)
