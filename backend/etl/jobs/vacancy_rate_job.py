"""
Vacancy Rate Ingestion Job.

Scheduled job for scraping vacancy rate data from various sources.
"""
import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List

from etl.jobs.rental_listings_job import JobResult
from etl.loaders import VacancyRateLoader
from etl.monitoring import ETLLogger, log_execution_time
from etl.scrapers import DomainScraper, RealEstateScraper
from etl.transformers import VacancyRateTransformer

logger = logging.getLogger(__name__)


class VacancyRateJob:
    """
    Job for ingesting vacancy rate data.

    Scrapes vacancy rates from Domain and RealEstate for monitored suburbs.
    """

    # Suburbs to monitor for vacancy rates
    MONITORED_SUBURBS = [
        {"suburb": "Surry Hills", "state": "NSW"},
        {"suburb": "Richmond", "state": "VIC"},
        {"suburb": "Brisbane City", "state": "QLD"},
        {"suburb": "Northbridge", "state": "WA"},
        {"suburb": "Adelaide", "state": "SA"},
    ]

    def __init__(self):
        """Initialize the job."""
        self.logger = ETLLogger("vacancy_rate_job")
        self.transformer = VacancyRateTransformer()
        self.loader = VacancyRateLoader(batch_size=200)

    @log_execution_time("vacancy_rates")
    async def run(self) -> JobResult:
        """Run the vacancy rate ingestion job."""
        result = JobResult(
            success=False,
            job_name="vacancy_rates",
            started_at=datetime.now(),
        )

        try:
            self.logger.info("Starting vacancy rate ingestion job")

            all_vacancy_data = []

            for suburb_info in self.MONITORED_SUBURBS:
                vacancy_data = await self._scrape_vacancy_rate(
                    suburb_info["suburb"],
                    suburb_info["state"],
                )

                if vacancy_data:
                    all_vacancy_data.append(vacancy_data)

            result.records_processed = len(all_vacancy_data)

            # Transform
            transform_result = await self.transformer.transform_batch(all_vacancy_data)
            transformed = transform_result.metadata.get("transformed", [])

            # Load
            if transformed:
                load_result = await self.loader.load_batch(transformed)
                result.records_succeeded = load_result.total_affected
                self.logger.info(f"Loaded {load_result.total_affected} vacancy records")

            result.success = True

        except Exception as e:
            self.logger.error(f"Vacancy rate job failed: {e}", exc_info=True)
            result.errors.append(str(e))

        finally:
            result.completed_at = datetime.now()

        return result

    async def _scrape_vacancy_rate(self, suburb: str, state: str) -> Dict[str, Any]:
        """Scrape vacancy rate for a suburb."""
        # Note: Real-time vacancy rates may require premium API access
        # This is a placeholder implementation

        vacancy_data = {
            "suburb": suburb,
            "state": state,
            "source": "domain",
            "scraped_at": datetime.now().isoformat(),
        }

        # Try to get from Domain market statistics
        try:
            async with DomainScraper() as scraper:
                stats_result = await scraper.scrape_market_statistics(suburb, state)

                if stats_result.success and stats_result.data:
                    stats = stats_result.data[0]
                    rental_data = stats.get("rental", {})

                    vacancy_data.update({
                        "vacancy_rate": rental_data.get("vacancy_rate"),
                        "period_year": datetime.now().year,
                        "period_month": datetime.now().month,
                    })

        except Exception as e:
            self.logger.warning(f"Could not fetch vacancy rate for {suburb}: {e}")

        return vacancy_data

    async def update_vacancy_for_suburb(
        self,
        suburb: str,
        state: str,
    ) -> JobResult:
        """Update vacancy rate for a specific suburb."""
        result = JobResult(
            success=False,
            job_name="vacancy_rate_single",
            started_at=datetime.now(),
        )

        try:
            vacancy_data = await self._scrape_vacancy_rate(suburb, state)

            if vacancy_data and vacancy_data.get("vacancy_rate"):
                result.records_processed = 1

                transformed = self.transformer.transform(vacancy_data)

                if transformed:
                    load_result = await self.loader.load_batch([transformed])
                    result.records_succeeded = load_result.total_affected

                result.success = True

        except Exception as e:
            self.logger.error(f"Suburb vacancy update failed: {e}", exc_info=True)
            result.errors.append(str(e))

        finally:
            result.completed_at = datetime.now()

        return result
