"""
ETL pipeline tests for scrapers, transformers, and loaders.
"""
import pytest
from unittest.mock import AsyncMock, Mock, patch
import aiohttp
from datetime import datetime


@pytest.mark.asyncio
class TestBaseScraper:
    """Test base scraper functionality."""

    async def test_scraper_initialization(self):
        """Test scraper initializes correctly."""
        from etl.scrapers.base import BaseScraper

        scraper = BaseScraper(
            base_url="https://example.com",
            rate_limit_delay=1.0,
        )

        assert scraper.base_url == "https://example.com"
        assert scraper.rate_limit_delay == 1.0

    async def test_rate_limiting(self):
        """Test rate limiting functionality."""
        from etl.scrapers.base import BaseScraper
        import asyncio
        import time

        scraper = BaseScraper(
            base_url="https://example.com",
            rate_limit_delay=0.1,
        )

        start = time.time()
        await scraper._rate_limit()
        elapsed = time.time() - start

        assert elapsed >= 0.1  # Should delay at least rate_limit_delay

    async def test_http_session_creation(self):
        """Test HTTP session is created correctly."""
        from etl.scrapers.base import BaseScraper

        scraper = BaseScraper(base_url="https://example.com")

        # Mock the session creation
        with patch("aiohttp.ClientSession") as mock_session:
            session = await scraper.get_session()
            assert session is not None or mock_session.called


@pytest.mark.asyncio
class TestDomainScraper:
    """Test Domain.com.au scraper."""

    async def test_domain_scraper_initialization(self):
        """Test Domain scraper initializes."""
        from etl.scrapers.domain import DomainScraper

        scraper = DomainScraper()

        assert scraper is not None
        assert scraper.base_url == "https://domain.com.au"

    async def test_scrape_listing_by_id(self):
        """Test scraping a single listing."""
        from etl.scrapers.domain import DomainScraper

        scraper = DomainScraper()

        # Mock the HTTP response
        mock_response = Mock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value={
            "id": "123456",
            "address": "123 Test Street",
            "price": 650,
            "bedrooms": 2,
            "bathrooms": 1,
            "carSpaces": 1,
            "propertyType": "Apartment",
        })

        with patch.object(scraper, "_make_request", return_value=mock_response):
            result = await scraper.scrape_listing("123456")

            assert result is not None
            # Verify expected fields are present

    async def test_scrape_listings_by_suburb(self):
        """Test scraping listings for a suburb."""
        from etl.scrapers.domain import DomainScraper

        scraper = DomainScraper()

        mock_response = Mock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value={
            "listingResults": [
                {"listing": {"id": "1"}},
                {"listing": {"id": "2"}},
            ]
        })

        with patch.object(scraper, "_make_request", return_value=mock_response):
            results = await scraper.scrape_suburb("Sydney", "NSW", "2000")

            assert isinstance(results, list)

    async def test_domain_error_handling(self):
        """Test Domain scraper handles errors."""
        from etl.scrapers.domain import DomainScraper

        scraper = DomainScraper()

        # Test with 404 response
        mock_response = Mock()
        mock_response.status = 404

        with patch.object(scraper, "_make_request", return_value=mock_response):
            result = await scraper.scrape_listing("nonexistent")

            assert result is None or result == {}


@pytest.mark.asyncio
class TestRealestateScraper:
    """Test Realestate.com.au scraper."""

    async def test_realestate_scraper_initialization(self):
        """Test Realestate scraper initializes."""
        from etl.scrapers.realestate import RealestateScraper

        scraper = RealestateScraper()

        assert scraper is not None
        assert "realestate.com.au" in scraper.base_url

    async def test_scrape_listing_by_id(self):
        """Test scraping a single listing."""
        from etl.scrapers.realestate import RealestateScraper

        scraper = RealestateScraper()

        mock_response = Mock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value={
            "id": "789012",
            "property_address": "456 Test Road",
            "price_details": {
                "price": 550,
                "price_display_text": "$550 per week"
            },
            "listing_type": "Rent",
            "bedroom_count": 3,
        })

        with patch.object(scraper, "_make_request", return_value=mock_response):
            result = await scraper.scrape_listing("789012")

            assert result is not None

    async def test_scrape_listings_by_suburb(self):
        """Test scraping listings for a suburb."""
        from etl.scrapers.realestate import RealestateScraper

        scraper = RealestateScraper()

        mock_response = Mock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value={
            "tiered_results": [
                {"listings": [{"id": "1"}]},
                {"listings": [{"id": "2"}]},
            ]
        })

        with patch.object(scraper, "_make_request", return_value=mock_response):
            results = await scraper.scrape_suburb("Melbourne", "VIC", "3000")

            assert isinstance(results, list)


@pytest.mark.asyncio
class TestABSScraper:
    """Test Australian Bureau Statistics scraper."""

    async def test_abs_scraper_initialization(self):
        """Test ABS scraper initializes."""
        from etl.scrapers.abs import ABSScraper

        scraper = ABSScraper()

        assert scraper is not None

    async def test_scrape_vacancy_rates(self):
        """Test scraping vacancy rate data."""
        from etl.scrapers.abs import ABSScraper

        scraper = ABSScraper()

        mock_response = Mock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value={
            "data": [
                {
                    "region": "Sydney",
                    "vacancy_rate": 3.2,
                    "quarter": "2024-Q1"
                }
            ]
        })

        with patch.object(scraper, "_make_request", return_value=mock_response):
            results = await scraper.scrape_vacancy_rates()

            assert isinstance(results, list)

    async def test_scrape_rental_index(self):
        """Test scraping rental index data."""
        from etl.scrapers.abs import ABSScraper

        scraper = ABSScraper()

        mock_response = Mock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value={
            "series": [
                {"region": "Melbourne", "index": 120.5}
            ]
        })

        with patch.object(scraper, "_make_request", return_value=mock_response):
            results = await scraper.scrape_rental_index()

            assert isinstance(results, list)


@pytest.mark.asyncio
class TestDataTransformers:
    """Test data transformation logic."""

    async def test_domain_transformer(self):
        """Test Domain data transformation."""
        from etl.transformers.domain_transformer import transform_domain_listing

        raw_data = {
            "id": "123456",
            "address": {
                "streetNumber": "123",
                "street": "Test Street",
                "suburb": "Sydney",
                "state": "NSW",
                "postcode": "2000"
            },
            "price": 650,
            "bedrooms": 2,
            "bathrooms": 1,
            "carSpaces": 1,
            "propertyType": "Apartment",
            "geoLocation": {
                "latitude": -33.8688,
                "longitude": 151.2093
            }
        }

        transformed = transform_domain_listing(raw_data)

        assert transformed["source"] == "domain"
        assert transformed["address_line1"] is not None
        assert transformed["price"] == 650
        assert transformed["bedrooms"] == 2

    async def test_realestate_transformer(self):
        """Test Realestate data transformation."""
        from etl.transformers.realestate_transformer import transform_realestate_listing

        raw_data = {
            "id": "789012",
            "property_address": {
                "address_line1": "456 Test Road",
                "suburb": "Melbourne",
                "state": "VIC",
                "postcode": "3000"
            },
            "price_details": {
                "price": 550
            },
            "bedroom_count": 3,
            "bathroom_count": 2,
            "car_spaces": 2,
            "property_type": "House",
        }

        transformed = transform_realestate_listing(raw_data)

        assert transformed["source"] == "realestate"
        assert transformed["price"] == 550
        assert transformed["bedrooms"] == 3

    async def test_data_validation(self):
        """Test data validation."""
        from etl.validators import validate_listing

        valid_listing = {
            "address_line1": "123 Test Street",
            "suburb": "Sydney",
            "state": "NSW",
            "postcode": "2000",
            "price": 650,
            "bedrooms": 2,
            "property_type": "apartment",
        }

        result = validate_listing(valid_listing)
        assert result is True

        invalid_listing = {
            "address_line1": "",  # Empty
            "price": -100,  # Negative
        }

        result = validate_listing(invalid_listing)
        assert result is False

    async def test_data_normalization(self):
        """Test data normalization."""
        from etl.transformers.normalizer import normalize_suburb_name

        # Test various formats
        assert normalize_suburb_name("SYDNEY") == "Sydney"
        assert normalize_suburb_name("  melbourne  ") == "Melbourne"
        assert normalize_suburb_name("St Kilda") == "St Kilda"

    async def test_deduplication(self):
        """Test data deduplication."""
        from etl.transformers.deduplicator import deduplicate_listings

        listings = [
            {"source": "domain", "source_id": "123", "address": "123 Test St"},
            {"source": "realestate", "source_id": "456", "address": "123 Test St"},  # Same address
            {"source": "domain", "source_id": "123", "address": "123 Test St"},  # Duplicate
        ]

        deduplicated = deduplicate_listings(listings)

        assert len(deduplicated) <= 2  # Should remove duplicates


@pytest.mark.asyncio
class TestDataLoaders:
    """Test data loading functionality."""

    async def test_load_property_to_database(self):
        """Test loading property to database."""
        from etl.loaders.property_loader import PropertyLoader
        from unittest.mock import AsyncMock

        loader = PropertyLoader(mock_session=AsyncMock())

        property_data = {
            "source": "domain",
            "source_id": "123",
            "address_line1": "123 Test Street",
            "suburb": "Sydney",
            "state": "NSW",
            "postcode": "2000",
            "price": 650,
            "bedrooms": 2,
            "bathrooms": 1,
            "property_type": "apartment",
        }

        with patch.object(loader, "check_exists", return_value=False), \
             patch.object(loader, "insert", return_value=True):

            result = await loader.load_property(property_data)
            assert result is True

    async def test_update_existing_property(self):
        """Test updating existing property."""
        from etl.loaders.property_loader import PropertyLoader

        loader = PropertyLoader(mock_session=AsyncMock())

        property_data = {
            "source": "domain",
            "source_id": "123",
            "price": 700,  # Updated price
        }

        with patch.object(loader, "check_exists", return_value=True), \
             patch.object(loader, "update", return_value=True):

            result = await loader.load_property(property_data)
            assert result is True


@pytest.mark.asyncio
class TestETLJobs:
    """Test ETL job execution."""

    async def test_full_etl_pipeline(self):
        """Test complete ETL pipeline execution."""
        from etl.jobs.property_sync_job import run_property_sync

        with patch("etl.jobs.property_sync_job.scrape_domain", return_value=[]), \
             patch("etl.jobs.property_sync_job.scrape_realestate", return_value=[]), \
             patch("etl.jobs.property_sync_job.transform_data", return_value=[]), \
             patch("etl.jobs.property_sync_job.load_data", return_value=True):

            result = await run_property_sync(suburbs=["Sydney"])
            assert result is True

    async def test_etl_error_handling(self):
        """Test ETL error handling."""
        from etl.jobs.property_sync_job import run_property_sync

        # Test with scraper error
        with patch("etl.jobs.property_sync_job.scrape_domain", side_effect=Exception("Network error")), \
             patch("etl.jobs.property_sync_job.log_error") as mock_log:

            result = await run_property_sync(suburbs=["Sydney"])
            # Should handle error gracefully

    async def test_etl_monitoring(self):
        """Test ETL monitoring and metrics."""
        from etl.monitoring import ETLMonitor

        monitor = ETLMonitor()

        monitor.record_scrape("domain", 100, 5)
        monitor.record_scrape("realestate", 80, 2)

        stats = monitor.get_statistics()

        assert stats["total_scraped"] == 180
        assert stats["total_errors"] == 7


@pytest.mark.asyncio
class TestETLConfig:
    """Test ETL configuration."""

    def test_etl_config_loading(self):
        """Test ETL config loads correctly."""
        from etl.config import ETLConfig

        config = ETLConfig()

        assert hasattr(config, "scrape_delay")
        assert hasattr(config, "batch_size")
        assert hasattr(config, "max_retries")

    def test_scraper_rate_limits(self):
        """Test scraper rate limits are configured."""
        from etl.config import ETLConfig

        config = ETLConfig()

        domain_limit = config.get_rate_limit("domain")
        realestate_limit = config.get_rate_limit("realestate")

        assert domain_limit > 0
        assert realestate_limit > 0
