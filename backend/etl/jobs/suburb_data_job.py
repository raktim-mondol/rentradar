"""
Suburb Data Ingestion Job.

Scheduled job for scraping suburb profile data from various sources.
"""
import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List

from etl.jobs.rental_listings_job import JobResult
from etl.loaders import SuburbLoader, SuburbStatsLoader
from etl.monitoring import ETLLogger, log_execution_time
from etl.scrapers import DomainScraper, RealEstateScraper
from etl.transformers import SuburbTransformer

logger = logging.getLogger(__name__)


class SuburbDataJob:
    """
    Job for ingesting suburb profile data from multiple sources.

    Scrapes and updates suburb information including demographics,
    market data, and geographic information.
    """

    # Priority suburbs to update (more frequently scraped)
    PRIORITY_SUBURBS = [
        {"suburb": "Surry Hills", "state": "NSW"},
        {"suburb": "Richmond", "state": "VIC"},
        {"suburb": "Fortitude Valley", "state": "QLD"},
        {"suburb": "Northbridge", "state": "WA"},
        {"suburb": "Norwood", "state": "SA"},
    ]

    def __init__(self):
        """Initialize the job."""
        self.logger = ETLLogger("suburb_data_job")
        self.transformer = SuburbTransformer()
        self.suburb_loader = SuburbLoader(batch_size=200)
        self.stats_loader = SuburbStatsLoader(batch_size=200)

    @log_execution_time("suburb_data")
    async def run(self) -> JobResult:
        """Run the suburb data ingestion job."""
        result = JobResult(
            success=False,
            job_name="suburb_data",
            started_at=datetime.now(),
        )

        try:
            self.logger.info("Starting suburb data ingestion job")

            # Process priority suburbs
            all_suburbs = []

            for suburb_info in self.PRIORITY_SUBURBS:
                suburb_data = await self._scrape_suburb(
                    suburb_info["suburb"],
                    suburb_info["state"],
                )

                if suburb_data:
                    all_suburbs.append(suburb_data)

            result.records_processed = len(all_suburbs)

            # Transform
            transform_result = await self.transformer.transform_batch(all_suburbs)
            transformed = transform_result.metadata.get("transformed", [])

            # Load suburbs
            if transformed:
                suburb_result = await self.suburb_loader.load_batch(transformed)
                result.records_succeeded += suburb_result.total_affected

                # Also load stats
                stats_records = []
                for suburb_data in transformed:
                    stats_record = self.transformer.create_suburb_stats_record(
                        suburb_data,
                        datetime.now().year,
                        datetime.now().month,
                    )
                    stats_records.append(stats_record)

                if stats_records:
                    stats_result = await self.stats_loader.load_batch(stats_records)
                    self.logger.info(f"Loaded {stats_result.total_affected} stats records")

            result.success = True

        except Exception as e:
            self.logger.error(f"Suburb data job failed: {e}", exc_info=True)
            result.errors.append(str(e))

        finally:
            result.completed_at = datetime.now()

        return result

    async def _scrape_suburb(self, suburb: str, state: str) -> Dict[str, Any]:
        """Scrape data for a single suburb from all sources."""
        combined_data = {"suburb": suburb, "state": state}

        # Try Domain first
        try:
            async with DomainScraper() as scraper:
                domain_result = await scraper.scrape_suburb_data(suburb, state)
                if domain_result.success and domain_result.data:
                    combined_data.update(domain_result.data[0])
                    self.logger.info(f"Got suburb data from Domain: {suburb}")
        except Exception as e:
            self.logger.warning(f"Domain suburb scrape failed: {e}")

        # Try RealEstate for additional data
        try:
            async with RealEstateScraper() as scraper:
                re_result = await scraper.scrape_market_trends(suburb, state)
                if re_result.success and re_result.data:
                    # Merge market trends
                    combined_data.update(re_result.data[0])
                    self.logger.info(f"Got market data from RE: {suburb}")
        except Exception as e:
            self.logger.warning(f"RE suburb scrape failed: {e}")

        return combined_data

    async def update_suburb(self, suburb: str, state: str) -> JobResult:
        """Update data for a specific suburb on demand."""
        result = JobResult(
            success=False,
            job_name="suburb_data_single",
            started_at=datetime.now(),
        )

        try:
            suburb_data = await self._scrape_suburb(suburb, state)

            if suburb_data:
                result.records_processed = 1

                # Transform
                transformed = self.transformer.transform(suburb_data)

                if transformed:
                    # Load
                    load_result = await self.suburb_loader.load_batch([transformed])
                    result.records_succeeded = load_result.total_affected

                    # Also load stats
                    stats_record = self.transformer.create_suburb_stats_record(
                        transformed,
                        datetime.now().year,
                        datetime.now().month,
                    )

                    await self.stats_loader.load_batch([stats_record])

                result.success = True

        except Exception as e:
            self.logger.error(f"Suburb update failed: {e}", exc_info=True)
            result.errors.append(str(e))

        finally:
            result.completed_at = datetime.now()

        return result
