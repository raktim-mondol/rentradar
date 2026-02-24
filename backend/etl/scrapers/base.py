"""
Base Scraper Class.

Abstract base class for all data scrapers providing common functionality
including rate limiting, retry logic, error handling, and response parsing.
"""
import asyncio
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, AsyncGenerator, Callable, Dict, List, Optional, TypeVar, Union

import httpx

from etl.config import etl_config, ScrapingConfig
from etl.rate_limiter import RateLimiter, with_retry
from etl.monitoring import ETLLogger, JobStatus, etl_metrics
from etl.utils.async_helpers import AsyncTaskManager

T = TypeVar("T")
logger = logging.getLogger(__name__)


@dataclass
class ScrapingResult:
    """Result of a scraping operation."""

    source: str
    success: bool
    data: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    records_fetched: int = 0
    records_filtered: int = 0
    next_page_token: Optional[str] = None
    has_more: bool = False
    rate_limit_hits: int = 0
    retry_count: int = 0

    @property
    def duration_seconds(self) -> Optional[float]:
        """Get duration in seconds."""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None

    @property
    def total_records(self) -> int:
        """Get total records (fetched + filtered)."""
        return self.records_fetched + self.records_filtered

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "source": self.source,
            "success": self.success,
            "records_fetched": self.records_fetched,
            "records_filtered": self.records_filtered,
            "total_records": self.total_records,
            "errors_count": len(self.errors),
            "duration_seconds": self.duration_seconds,
            "has_more": self.has_more,
            "rate_limit_hits": self.rate_limit_hits,
            "retry_count": self.retry_count,
            "metadata": self.metadata,
        }


@dataclass
class ScrapingRequest:
    """Configuration for a scraping request."""

    endpoint: str
    method: str = "GET"
    params: Dict[str, Any] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    body: Optional[Dict[str, Any]] = None
    timeout: int = 30


class BaseScraper(ABC):
    """
    Abstract base class for data scrapers.

    Provides common functionality for all scrapers including:
    - Rate limiting
    - Retry logic with exponential backoff
    - Error handling and logging
    - Response parsing
    - Pagination support
    """

    def __init__(
        self,
        source_name: str,
        config: Optional[ScrapingConfig] = None,
    ):
        """
        Initialize base scraper.

        Args:
            source_name: Name of the data source
            config: Scraping configuration (uses default if not provided)
        """
        self.source_name = source_name
        self.config = config or etl_config.get_source_config(source_name)
        self.logger = ETLLogger(f"scraper.{source_name}")

        # Rate limiter
        self.rate_limiter = RateLimiter(self.config)

        # Task manager for concurrent operations
        self.task_manager = AsyncTaskManager(
            max_concurrent=self.config.concurrent_requests
        )

        # HTTP client session (created on first use)
        self._client: Optional[httpx.AsyncClient] = None

        # Statistics
        self._total_requests = 0
        self._total_errors = 0
        self._total_rate_limits = 0

    @property
    def client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None:
            timeout = httpx.Timeout(self.config.timeout_seconds)
            limits = httpx.Limits(
                max_keepalive_connections=20,
                max_connections=50,
            )
            self._client = httpx.AsyncClient(
                timeout=timeout,
                limits=limits,
            )
        return self._client

    async def close(self) -> None:
        """Close the HTTP client and cleanup resources."""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self):
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()

    @abstractmethod
    async def scrape_listings(
        self,
        suburb: Optional[str] = None,
        state: Optional[str] = None,
        postcode: Optional[str] = None,
        property_type: Optional[str] = None,
        min_price: Optional[int] = None,
        max_price: Optional[int] = None,
        bedrooms: Optional[int] = None,
        limit: int = 100,
    ) -> ScrapingResult:
        """
        Scrape property listings.

        Args:
            suburb: Suburb name filter
            state: State filter
            postcode: Postcode filter
            property_type: Property type filter
            min_price: Minimum price filter
            max_price: Maximum price filter
            bedrooms: Number of bedrooms filter
            limit: Maximum number of listings to fetch

        Returns:
            ScrapingResult with fetched data
        """
        pass

    @abstractmethod
    async def scrape_suburb_data(
        self,
        suburb: str,
        state: str,
    ) -> ScrapingResult:
        """
        Scrape data for a specific suburb.

        Args:
            suburb: Suburb name
            state: State code

        Returns:
            ScrapingResult with suburb data
        """
        pass

    @abstractmethod
    def parse_listing(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse raw listing data into standard format.

        Args:
            raw_data: Raw data from source

        Returns:
            Normalized listing data
        """
        pass

    async def make_request(
        self,
        request: ScrapingRequest,
        retry_on_rate_limit: bool = True,
    ) -> httpx.Response:
        """
        Make an HTTP request with rate limiting and retry logic.

        Args:
            request: ScrapingRequest configuration
            retry_on_rate_limit: Whether to retry on rate limit errors

        Returns:
            HTTP response

        Raises:
            httpx.HTTPError: If request fails after retries
        """
        await self.rate_limiter.acquire()

        url = f"{self.config.api_url}/{request.endpoint.lstrip('/')}"
        self._total_requests += 1

        try:
            self.logger.debug(
                f"Making {request.method} request to {url}",
                context={"params": request.params},
            )

            if request.method.upper() == "GET":
                response = await self.client.get(
                    url,
                    params=request.params,
                    headers=request.headers,
                )
            elif request.method.upper() == "POST":
                response = await self.client.post(
                    url,
                    json=request.body,
                    params=request.params,
                    headers=request.headers,
                )
            else:
                raise ValueError(f"Unsupported method: {request.method}")

            # Handle rate limiting
            if response.status_code == 429:
                self._total_rate_limits += 1
                await self.rate_limiter.record_failure(429)

                if retry_on_rate_limit:
                    retry_after = int(response.headers.get("Retry-After", 60))
                    self.logger.warning(
                        f"Rate limited, waiting {retry_after}s"
                    )
                    await asyncio.sleep(retry_after)
                    return await self.make_request(request, retry_on_rate_limit=False)

            # Check for other errors
            response.raise_for_status()
            await self.rate_limiter.record_success()

            return response

        except httpx.HTTPStatusError as e:
            self._total_errors += 1
            self.logger.error(
                f"HTTP error: {e.response.status_code}",
                context={"url": str(e.request.url)},
            )
            raise

        except httpx.RequestError as e:
            self._total_errors += 1
            self.logger.error(f"Request error: {e}")
            raise

    @with_retry(max_retries=3)
    async def make_request_with_retry(
        self,
        request: ScrapingRequest,
    ) -> httpx.Response:
        """
        Make a request with automatic retry on failure.

        Args:
            request: ScrapingRequest configuration

        Returns:
            HTTP response
        """
        return await self.make_request(request)

    async def fetch_paginated(
        self,
        request: ScrapingRequest,
        max_pages: Optional[int] = None,
        max_records: Optional[int] = None,
        page_param: str = "page",
        page_size_param: str = "pageSize",
        page_size: int = 100,
    ) -> AsyncGenerator[List[Dict[str, Any]], None]:
        """
        Fetch paginated data from an API.

        Args:
            request: Base request configuration
            max_pages: Maximum number of pages to fetch
            max_records: Maximum number of records to fetch
            page_param: Query parameter name for page number
            page_size_param: Query parameter name for page size
            page_size: Number of records per page

        Yields:
            Lists of records from each page
        """
        page = 1
        total_records = 0
        has_more = True

        while has_more:
            # Check limits
            if max_pages and page > max_pages:
                self.logger.info(f"Reached max pages limit: {max_pages}")
                break

            if max_records and total_records >= max_records:
                self.logger.info(f"Reached max records limit: {max_records}")
                break

            # Update request with pagination params
            page_request = ScrapingRequest(
                endpoint=request.endpoint,
                method=request.method,
                params={
                    **request.params,
                    page_param: page,
                    page_size_param: page_size,
                },
                headers=request.headers,
                body=request.body,
            )

            try:
                response = await self.make_request(page_request)
                data = response.json()

                # Extract records - different APIs use different structures
                records = self._extract_records(data)

                if not records:
                    has_more = False
                    break

                total_records += len(records)
                yield records

                # Check if there are more pages
                has_more = self._has_more_pages(data)

                page += 1

            except Exception as e:
                self.logger.error(f"Error fetching page {page}: {e}", exc_info=e)
                break

    def _extract_records(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract records from API response data."""
        # Common patterns - override in subclasses for specific APIs
        if "data" in data and isinstance(data["data"], list):
            return data["data"]
        if "results" in data and isinstance(data["results"], list):
            return data["results"]
        if "items" in data and isinstance(data["items"], list):
            return data["items"]
        if "listings" in data and isinstance(data["listings"], list):
            return data["listings"]
        if isinstance(data, list):
            return data
        return []

    def _has_more_pages(self, data: Dict[str, Any]) -> bool:
        """Check if there are more pages to fetch."""
        # Common patterns - override in subclasses
        if "pagination" in data:
            return data["pagination"].get("has_more", False)
        if "hasMore" in data:
            return data["hasMore"]
        if "next_page" in data:
            return data["next_page"] is not None
        return False

    def get_stats(self) -> Dict[str, Any]:
        """Get scraper statistics."""
        return {
            "source": self.source_name,
            "total_requests": self._total_requests,
            "total_errors": self._total_errors,
            "total_rate_limits": self._total_rate_limits,
            "rate_limiter": self.rate_limiter.get_stats(),
        }

    async def health_check(self) -> bool:
        """
        Check if the scraper can connect to its data source.

        Returns:
            True if healthy, False otherwise
        """
        try:
            request = ScrapingRequest(endpoint="/")
            response = await self.make_request(request)
            return response.status_code < 500
        except Exception as e:
            self.logger.warning(f"Health check failed: {e}")
            return False


class Paginator:
    """
    Helper class for managing pagination in scrapers.

    Supports various pagination strategies including offset-based,
    cursor-based, and page-based pagination.
    """

    def __init__(
        self,
        strategy: str = "page",
        page_size: int = 100,
        max_records: Optional[int] = None,
    ):
        """
        Initialize paginator.

        Args:
            strategy: Pagination strategy ('page', 'offset', 'cursor')
            page_size: Number of records per page
            max_records: Maximum records to fetch
        """
        self.strategy = strategy
        self.page_size = page_size
        self.max_records = max_records
        self._current_page = 1
        self._current_offset = 0
        self._current_cursor: Optional[str] = None
        self._total_fetched = 0

    def get_params(self) -> Dict[str, Any]:
        """Get pagination parameters for request."""
        if self.strategy == "page":
            return {"page": self._current_page, "pageSize": self.page_size}
        elif self.strategy == "offset":
            return {"offset": self._current_offset, "limit": self.page_size}
        elif self.strategy == "cursor":
            params = {"limit": self.page_size}
            if self._current_cursor:
                params["cursor"] = self._current_cursor
            return params
        return {}

    def advance(self, next_cursor: Optional[str] = None) -> bool:
        """
        Advance to next page.

        Args:
            next_cursor: Next cursor for cursor-based pagination

        Returns:
            True if should continue, False if limit reached
        """
        # Check record limit
        if self.max_records and self._total_fetched >= self.max_records:
            return False

        if self.strategy == "page":
            self._current_page += 1
        elif self.strategy == "offset":
            self._current_offset += self.page_size
        elif self.strategy == "cursor":
            self._current_cursor = next_cursor

        return True

    def record_fetched(self, count: int) -> None:
        """Record number of records fetched from last page."""
        self._total_fetched += count

    def should_continue(self, record_count: int) -> bool:
        """Check if should continue fetching."""
        if record_count == 0:
            return False
        if self.max_records and self._total_fetched >= self.max_records:
            return False
        return True
