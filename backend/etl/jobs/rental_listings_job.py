"""
Rental Listings Ingestion Job.

Scheduled job for scraping rental listings from various sources.
"""
import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from etl.jobs.scheduler import JobConfig
from etl.loaders import ListingLoader
from etl.monitoring import ETLLogger, log_execution_time
from etl.scrapers import DomainScraper, RealEstateScraper
from etl.transformers import ListingTransformer

logger = logging.getLogger(__name__)


@dataclass
class JobResult:
    """Result of a job execution."""

    success: bool
    job_name: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    records_processed: int = 0
    records_succeeded: int = 0
    records_failed: int = 0
    source_results: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "success": self.success,
            "job_name": self.job_name,
            "records_processed": self.records_processed,
            "records_succeeded": self.records_succeeded,
            "records_failed": self.records_failed,
            "source_results": self.source_results,
            "duration_seconds": (
                (self.completed_at - self.started_at).total_seconds()
                if self.completed_at
                else None
            ),
        }


class RentalListingsJob:
    """
    Job for ingesting rental listings from multiple sources.

    Scrapes Domain, RealEstate.com.au, and other sources for new
    and updated rental listings.
    """

    def __init__(self):
        """Initialize the job."""
        self.logger = ETLLogger("rental_listings_job")
        self.transformer = ListingTransformer()
        self.loader = ListingLoader(batch_size=500)

        # State-specific limits for scraping
        self.state_limits = {
            "NSW": 200,
            "VIC": 200,
            "QLD": 150,
            "WA": 100,
            "SA": 80,
            "TAS": 50,
            "ACT": 50,
            "NT": 30,
        }

    @log_execution_time("rental_listings")
    async def run(self) -> JobResult:
        """
        Run the rental listings ingestion job.

        Returns:
            JobResult with execution statistics
        """
        result = JobResult(
            success=False,
            job_name="rental_listings",
            started_at=datetime.now(),
        )

        try:
            self.logger.info("Starting rental listings ingestion job")

            # Process all sources
            all_listings = []

            # Scrape from Domain
            domain_listings = await self._scrape_domain()
            all_listings.extend(domain_listings)
            result.source_results["domain"] = {
                "count": len(domain_listings),
                "success": True,
            }

            # Scrape from RealEstate
            re_listings = await self._scrape_realestate()
            all_listings.extend(re_listings)
            result.source_results["realestate"] = {
                "count": len(re_listings),
                "success": True,
            }

            result.records_processed = len(all_listings)

            # Transform listings
            self.logger.info(f"Transforming {len(all_listings)} listings")
            transform_result = await self.transformer.transform_batch(all_listings)

            transformed_listings = transform_result.metadata.get("transformed", [])
            result.records_succeeded = len(transformed_listings)
            result.records_failed = transform_result.failed_count

            # Load to database
            if transformed_listings:
                self.logger.info(f"Loading {len(transformed_listings)} listings")
                load_result = await self.loader.load_batch(transformed_listings)

                self.logger.info(
                    f"Load complete: {load_result.inserted_count} inserted, "
                    f"{load_result.updated_count} updated"
                )

            result.success = True

        except Exception as e:
            self.logger.error(f"Rental listings job failed: {e}", exc_info=True)
            result.errors.append(str(e))

        finally:
            result.completed_at = datetime.now()

        return result

    async def _scrape_domain(self) -> List[Dict[str, Any]]:
        """Scrape listings from Domain."""
        listings = []

        async with DomainScraper() as scraper:
            for state, limit in self.state_limits.items():
                try:
                    self.logger.info(f"Scraping Domain listings for {state}")

                    scrape_result = await scraper.scrape_listings(
                        state=state,
                        limit=limit,
                    )

                    if scrape_result.success:
                        listings.extend(scrape_result.data)
                        self.logger.info(
                            f"Got {len(scrape_result.data)} listings from Domain {state}"
                        )

                except Exception as e:
                    self.logger.error(f"Domain scrape failed for {state}: {e}")

        return listings

    async def _scrape_realestate(self) -> List[Dict[str, Any]]:
        """Scrape listings from RealEstate.com.au."""
        listings = []

        async with RealEstateScraper() as scraper:
            for state, limit in self.state_limits.items():
                try:
                    self.logger.info(f"Scraping RE listings for {state}")

                    scrape_result = await scraper.scrape_listings(
                        state=state,
                        limit=limit,
                    )

                    if scrape_result.success:
                        listings.extend(scrape_result.data)
                        self.logger.info(
                            f"Got {len(scrape_result.data)} listings from RE {state}"
                        )

                except Exception as e:
                    self.logger.error(f"RE scrape failed for {state}: {e}")

        return listings

    async def run_for_suburb(
        self,
        suburb: str,
        state: str,
        property_type: Optional[str] = None,
    ) -> JobResult:
        """
        Run scraping for a specific suburb.

        Args:
            suburb: Suburb name
            state: State code
            property_type: Optional property type filter

        Returns:
            JobResult
        """
        result = JobResult(
            success=False,
            job_name="rental_listings_suburb",
            started_at=datetime.now(),
        )

        try:
            all_listings = []

            # Scrape from Domain
            async with DomainScraper() as scraper:
                scrape_result = await scraper.scrape_listings(
                    suburb=suburb,
                    state=state,
                    property_type=property_type,
                    limit=100,
                )

                if scrape_result.success:
                    all_listings.extend(scrape_result.data)
                    result.source_results["domain"] = {
                        "count": len(scrape_result.data),
                        "success": True,
                    }

            # Scrape from RealEstate
            async with RealEstateScraper() as scraper:
                scrape_result = await scraper.scrape_listings(
                    suburb=suburb,
                    state=state,
                    property_type=property_type,
                    limit=100,
                )

                if scrape_result.success:
                    all_listings.extend(scrape_result.data)
                    result.source_results["realestate"] = {
                        "count": len(scrape_result.data),
                        "success": True,
                    }

            result.records_processed = len(all_listings)

            # Transform and load
            if all_listings:
                transform_result = await self.transformer.transform_batch(all_listings)
                transformed = transform_result.metadata.get("transformed", [])

                if transformed:
                    load_result = await self.loader.load_batch(transformed)
                    result.records_succeeded = load_result.total_affected

            result.success = True

        except Exception as e:
            self.logger.error(f"Suburb scrape failed: {e}", exc_info=True)
            result.errors.append(str(e))

        finally:
            result.completed_at = datetime.now()

        return result
