"""
Rate limiting with exponential backoff for API requests.

Implements token bucket rate limiting and exponential backoff retry logic
to respect API quotas and handle transient failures gracefully.
"""
import asyncio
import logging
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import wraps
from typing import Awaitable, Callable, Optional, TypeVar

import httpx

logger = logging.getLogger(__name__)

T = TypeVar("T")


@dataclass
class RateLimitConfig:
    """Configuration for rate limiting."""

    requests_per_minute: int = 60
    requests_per_hour: int = 1000
    requests_per_day: int = 10000
    burst_allowance: int = 5
    initial_backoff_seconds: float = 1.0
    max_backoff_seconds: float = 60.0
    backoff_multiplier: float = 2.0
    max_retries: int = 5


@dataclass
class RateLimitState:
    """State tracking for rate limiting."""

    minute_requests: deque = field(default_factory=deque)
    hour_requests: deque = field(default_factory=deque)
    day_requests: deque = field(default_factory=deque)
    consecutive_failures: int = 0
    last_failure_time: Optional[datetime] = None
    last_request_time: Optional[datetime] = None
    in_backoff: bool = False
    backoff_until: Optional[datetime] = None


class RateLimiter:
    """
    Token bucket rate limiter with exponential backoff.

    Tracks requests across multiple time windows and enforces per-window limits.
    Implements exponential backoff when rate limits are hit or errors occur.
    """

    def __init__(self, config: Optional[RateLimitConfig] = None):
        """Initialize rate limiter with configuration."""
        self.config = config or RateLimitConfig()
        self.state = RateLimitState()
        self._lock = asyncio.Lock()

    def _clean_old_requests(self, requests: deque, window_seconds: int) -> None:
        """Remove requests outside the time window."""
        cutoff = datetime.now() - timedelta(seconds=window_seconds)
        while requests and requests[0] < cutoff:
            requests.popleft()

    async def _check_limit(self, requests: deque, limit: int, window_seconds: int) -> bool:
        """Check if limit would be exceeded."""
        self._clean_old_requests(requests, window_seconds)
        return len(requests) < limit

    async def acquire(self, burst: bool = False) -> None:
        """
        Acquire permission to make a request.

        Args:
            burst: Whether this is a burst request (uses burst allowance)

        Raises:
            asyncio.TimeoutError: If rate limit cannot be acquired
        """
        async with self._lock:
            now = datetime.now()

            # Check if we're in backoff period
            if self.state.in_backoff and self.state.backoff_until:
                if now < self.state.backoff_until:
                    wait_time = (self.state.backoff_until - now).total_seconds()
                    logger.warning(f"In backoff period, waiting {wait_time:.1f}s")
                    await asyncio.sleep(min(wait_time, 5))
                else:
                    self.state.in_backoff = False
                    self.state.backoff_until = None
                    self.state.consecutive_failures = 0

            # Check all limits
            minute_limit = self.config.requests_per_minute + (
                self.config.burst_allowance if burst else 0
            )
            can_make_minute = await self._check_limit(
                self.state.minute_requests, minute_limit, 60
            )
            can_make_hour = await self._check_limit(
                self.state.hour_requests, self.config.requests_per_hour, 3600
            )
            can_make_day = await self._check_limit(
                self.state.day_requests, self.config.requests_per_day, 86400
            )

            if not (can_make_minute and can_make_hour and can_make_day):
                wait_time = 1.0
                if not can_make_minute:
                    # Wait for oldest request to expire from minute window
                    if self.state.minute_requests:
                        oldest = self.state.minute_requests[0]
                        wait_time = max(0, (oldest + timedelta(seconds=60) - now).total_seconds())
                elif not can_make_hour:
                    if self.state.hour_requests:
                        oldest = self.state.hour_requests[0]
                        wait_time = max(0, (oldest + timedelta(seconds=3600) - now).total_seconds())
                else:
                    if self.state.day_requests:
                        oldest = self.state.day_requests[0]
                        wait_time = max(0, (oldest + timedelta(seconds=86400) - now).total_seconds())

                logger.info(f"Rate limit reached, waiting {wait_time:.1f}s")
                await asyncio.sleep(min(wait_time, 60))

            # Record the request
            now = datetime.now()
            self.state.minute_requests.append(now)
            self.state.hour_requests.append(now)
            self.state.day_requests.append(now)
            self.state.last_request_time = now

    async def record_failure(self, status_code: Optional[int] = None) -> None:
        """
        Record a failure and trigger backoff if needed.

        Args:
            status_code: HTTP status code if available
        """
        async with self._lock:
            self.state.consecutive_failures += 1
            self.state.last_failure_time = datetime.now()

            # Enter backoff for rate limit errors or consecutive failures
            is_rate_limit = status_code == 429
            should_backoff = is_rate_limit or self.state.consecutive_failures >= 3

            if should_backoff and not self.state.in_backoff:
                backoff_duration = self._calculate_backoff()
                self.state.in_backoff = True
                self.state.backoff_until = datetime.now() + timedelta(seconds=backoff_duration)
                logger.warning(
                    f"Entering backoff for {backoff_duration:.1f}s "
                    f"(failures: {self.state.consecutive_failures}, status: {status_code})"
                )

    def _calculate_backoff(self) -> float:
        """Calculate exponential backoff duration."""
        backoff = self.config.initial_backoff_seconds * (
            self.config.backoff_multiplier ** (self.state.consecutive_failures - 1)
        )
        return min(backoff, self.config.max_backoff_seconds)

    async def record_success(self) -> None:
        """Record a successful request."""
        async with self._lock:
            self.state.consecutive_failures = 0
            self.state.in_backoff = False
            self.state.backoff_until = None

    def get_stats(self) -> dict:
        """Get current rate limiter statistics."""
        return {
            "requests_last_minute": len(self.state.minute_requests),
            "requests_last_hour": len(self.state.hour_requests),
            "requests_last_day": len(self.state.day_requests),
            "consecutive_failures": self.state.consecutive_failures,
            "in_backoff": self.state.in_backoff,
            "backoff_until": self.state.backoff_until.isoformat()
            if self.state.backoff_until
            else None,
        }


def with_rate_limit(
    rate_limiter: RateLimiter,
    burst: bool = False,
):
    """
    Decorator to apply rate limiting to an async function.

    Args:
        rate_limiter: RateLimiter instance
        burst: Whether to allow burst requests
    """

    def decorator(func: Callable[..., Awaitable[T]]) -> Callable[..., Awaitable[T]]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            await rate_limiter.acquire(burst=burst)
            try:
                result = await func(*args, **kwargs)
                await rate_limiter.record_success()
                return result
            except httpx.HTTPStatusError as e:
                await rate_limiter.record_failure(e.response.status_code)
                raise
            except Exception as e:
                await rate_limiter.record_failure()
                raise

        return wrapper

    return decorator


def with_retry(
    max_retries: int = 5,
    initial_backoff: float = 1.0,
    max_backoff: float = 60.0,
    backoff_multiplier: float = 2.0,
    retryable_exceptions: tuple = (httpx.HTTPError, asyncio.TimeoutError),
):
    """
    Decorator to add retry logic with exponential backoff.

    Args:
        max_retries: Maximum number of retry attempts
        initial_backoff: Initial backoff duration in seconds
        max_backoff: Maximum backoff duration in seconds
        backoff_multiplier: Multiplier for backoff duration
        retryable_exceptions: Exception types to retry on
    """

    def decorator(func: Callable[..., Awaitable[T]]) -> Callable[..., Awaitable[T]]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except retryable_exceptions as e:
                    last_exception = e

                    if attempt < max_retries:
                        backoff = min(
                            initial_backoff * (backoff_multiplier**attempt), max_backoff
                        )
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_retries + 1} failed: {e}. "
                            f"Retrying in {backoff:.1f}s"
                        )
                        await asyncio.sleep(backoff)
                    else:
                        logger.error(
                            f"All {max_retries + 1} attempts failed. "
                            f"Last error: {last_exception}"
                        )

            raise last_exception

        return wrapper

    return decorator


class APIRateLimitError(Exception):
    """Raised when rate limit is permanently exceeded."""

    pass
