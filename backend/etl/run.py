"""
ETL Runner - Main entry point for ETL operations.

Can be run as a standalone script or imported as a module.
"""
import asyncio
import logging
import sys
from datetime import datetime
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from etl.config import etl_config
from etl.jobs import initialize_jobs, get_scheduler
from etl.monitoring import ETLLogger, etl_health_checker

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

logger = logging.getLogger(__name__)


class ETLRunner:
    """
    Main ETL Runner.

    Manages the complete ETL pipeline lifecycle including:
    - Job scheduling
    - Health monitoring
    - Graceful shutdown
    """

    def __init__(self):
        """Initialize the ETL runner."""
        self.logger = ETLLogger("runner")
        self.scheduler = None
        self.health_checker = etl_health_checker

    async def startup(self):
        """Initialize and start the ETL system."""
        self.logger.info("Starting ETL system...")

        # Check ETL is enabled
        if not etl_config.etl_enabled:
            self.logger.warning("ETL is disabled in configuration")
            return

        # Run health checks
        self.logger.info("Running system health checks...")
        health_results = await self.health_checker.run_all_checks()

        all_healthy = all(
            result.is_healthy for result in health_results.values()
        )

        if not all_healthy:
            self.logger.warning(
                "Some health checks failed. "
                "ETL will start but some jobs may fail."
            )
            for component, result in health_results.items():
                if not result.is_healthy:
                    self.logger.warning(
                        f"  - {component}: {result.message}"
                    )
        else:
            self.logger.info("All health checks passed")

        # Initialize jobs
        self.logger.info("Initializing ETL jobs...")
        await initialize_jobs()

        # Get scheduler
        self.scheduler = get_scheduler()

        # Start scheduler
        self.scheduler.start()

        self.logger.info("ETL system started successfully")

    async def shutdown(self):
        """Shutdown the ETL system gracefully."""
        self.logger.info("Shutting down ETL system...")

        if self.scheduler:
            self.scheduler.stop(wait=True)

        self.logger.info("ETL system shut down complete")

    async def run_scheduled(self):
        """Run the ETL system with scheduled jobs."""
        try:
            await self.startup()

            self.logger.info("ETL system running. Press Ctrl+C to stop.")

            # Keep running
            while True:
                await asyncio.sleep(60)

                # Periodic health check
                health = await self.health_checker.run_all_checks()
                self.logger.debug(f"Health status: {sum(1 for h in health.values() if h.is_healthy)}/{len(health)} components healthy")

        except asyncio.CancelledError:
            self.logger.info("Received shutdown signal")
        except KeyboardInterrupt:
            self.logger.info("Received keyboard interrupt")
        finally:
            await self.shutdown()

    async def run_once(self, job_name: str = None):
        """
        Run a specific job once immediately.

        Args:
            job_name: Name of job to run, or None for all jobs
        """
        await self.startup()

        if job_name:
            self.logger.info(f"Running job: {job_name}")
            self.scheduler.run_job_now(job_name)
        else:
            self.logger.info("Running all jobs once")
            # Trigger each job
            for job_id in self.scheduler.jobs.keys():
                self.scheduler.run_job_now(job_id)

        # Wait a bit for jobs to complete
        await asyncio.sleep(5)

        await self.shutdown()

    async def status(self) -> dict:
        """Get current ETL system status."""
        if not self.scheduler:
            return {"status": "not_started"}

        jobs_status = self.scheduler.get_all_jobs_status()
        health = await self.health_checker.run_all_checks()

        return {
            "status": "running" if self.scheduler._is_running else "stopped",
            "jobs": jobs_status,
            "health": {
                name: result.to_dict() for name, result in health.items()
            },
        }


async def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="RentRadar ETL Runner")
    parser.add_argument(
        "command",
        choices=["run", "once", "status", "health"],
        help="Command to run",
        nargs="?",
        default="run",
    )
    parser.add_argument(
        "--job",
        help="Specific job to run (for 'once' command)",
    )

    args = parser.parse_args()

    runner = ETLRunner()

    if args.command == "run":
        await runner.run_scheduled()
    elif args.command == "once":
        await runner.run_once(args.job)
    elif args.command == "status":
        await runner.startup()
        status = await runner.status()
        import json
        print(json.dumps(status, indent=2, default=str))
        await runner.shutdown()
    elif args.command == "health":
        await runner.startup()
        health = await runner.health_checker.run_all_checks()
        print("\nHealth Check Results:")
        print("=" * 50)
        for component, result in health.items():
            status = "✓ PASS" if result.is_healthy else "✗ FAIL"
            print(f"  [{status}] {component}: {result.message}")
            if result.details:
                for key, value in result.details.items():
                    print(f"      {key}: {value}")
        await runner.shutdown()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("ETL Runner stopped by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"ETL Runner failed: {e}", exc_info=True)
        sys.exit(1)
