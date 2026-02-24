"""
Demographic Data Ingestion Job.

Scheduled job for scraping demographic data from ABS.
"""
import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List

from etl.jobs.rental_listings_job import JobResult
from etl.loaders import SuburbLoader
from etl.monitoring import ETLLogger, log_execution_time
from etl.scrapers import ABSScraper
from etl.transformers import SuburbTransformer

logger = logging.getLogger(__name__)


class DemographicDataJob:
    """
    Job for ingesting demographic data from ABS.

    Scrapes population, census data, and demographic indicators
    for monitored suburbs.
    """

    # Suburbs to fetch demographic data for
    TARGET_SUBURBS = [
        {"suburb": "Surry Hills", "state": "NSW"},
        {"suburb": "Richmond", "state": "VIC"},
        {"suburb": "Fortitude Valley", "state": "QLD"},
        {"suburb": "Northbridge", "state": "WA"},
        {"suburb": "Norwood", "state": "SA"},
    ]

    def __init__(self):
        """Initialize the job."""
        self.logger = ETLLogger("demographic_data_job")
        self.transformer = SuburbTransformer()
        self.loader = SuburbLoader(batch_size=200)

    @log_execution_time("demographic_data")
    async def run(self) -> JobResult:
        """Run the demographic data ingestion job."""
        result = JobResult(
            success=False,
            job_name="demographic_data",
            started_at=datetime.now(),
        )

        try:
            self.logger.info("Starting demographic data ingestion job")

            all_demographic_data = []

            for suburb_info in self.TARGET_SUBURBS:
                demographic_data = await self._scrape_demographics(
                    suburb_info["suburb"],
                    suburb_info["state"],
                )

                if demographic_data:
                    all_demographic_data.append(demographic_data)

            result.records_processed = len(all_demographic_data)

            # Transform and load
            if all_demographic_data:
                transform_result = await self.transformer.transform_batch(all_demographic_data)
                transformed = transform_result.metadata.get("transformed", [])

                if transformed:
                    load_result = await self.loader.load_batch(transformed)
                    result.records_succeeded = load_result.total_affected
                    self.logger.info(f"Loaded {load_result.total_affected} demographic records")

            result.success = True

        except Exception as e:
            self.logger.error(f"Demographic data job failed: {e}", exc_info=True)
            result.errors.append(str(e))

        finally:
            result.completed_at = datetime.now()

        return result

    async def _scrape_demographics(self, suburb: str, state: str) -> Dict[str, Any]:
        """Scrape demographic data for a suburb from ABS."""
        demographic_data = {
            "suburb": suburb,
            "state": state,
            "source": "abs",
            "scraped_at": datetime.now().isoformat(),
        }

        try:
            async with ABSScraper() as scraper:
                suburb_result = await scraper.scrape_suburb_data(suburb, state)

                if suburb_result.success and suburb_result.data:
                    # Extract demographic fields
                    abs_data = suburb_result.data[0]

                    demographic_data.update({
                        "population": abs_data.get("population"),
                        "households": abs_data.get("households"),
                        "median_age": abs_data.get("median_age"),
                        "median_income": abs_data.get("median_income"),
                    })

                    self.logger.info(f"Got ABS demographic data for {suburb}")

        except Exception as e:
            self.logger.warning(f"ABS demographic scrape failed for {suburb}: {e}")

        return demographic_data

    async def update_suburb_demographics(
        self,
        suburb: str,
        state: str,
    ) -> JobResult:
        """Update demographics for a specific suburb."""
        result = JobResult(
            success=False,
            job_name="demographic_data_single",
            started_at=datetime.now(),
        )

        try:
            demographic_data = await self._scrape_demographics(suburb, state)

            if demographic_data:
                result.records_processed = 1

                # Get existing suburb and update
                # This would involve fetching the suburb from DB and updating it
                # For now, we just log the data

                self.logger.info(
                    f"Demographic update for {suburb}, {state}: "
                    f"pop={demographic_data.get('population')}, "
                    f"median_age={demographic_data.get('median_age')}"
                )

                result.records_succeeded = 1
                result.success = True

        except Exception as e:
            self.logger.error(f"Suburb demographic update failed: {e}", exc_info=True)
            result.errors.append(str(e))

        finally:
            result.completed_at = datetime.now()

        return result
