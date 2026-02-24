"""
Redis connection and caching utilities.
"""
import json
import logging
from typing import Any, Optional, TypeVar

import redis.asyncio as redis
from redis.asyncio import Redis
from redis.asyncio.connection import ConnectionPool

from app.core.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T")

# Global Redis connection pool
_redis_pool: Optional[ConnectionPool] = None


async def get_redis_pool() -> ConnectionPool:
    """
    Get or create Redis connection pool.

    Returns:
        Redis connection pool
    """
    global _redis_pool

    if _redis_pool is None:
        _redis_pool = ConnectionPool.from_url(
            settings.redis_url,
            decode_responses=True,
            max_connections=50,
        )
    return _redis_pool


async def get_redis() -> Redis:
    """
    Get Redis client from connection pool.

    Returns:
        Redis client
    """
    pool = await get_redis_pool()
    return Redis(connection_pool=pool)


async def close_redis() -> None:
    """Close Redis connection pool."""
    global _redis_pool
    if _redis_pool:
        await _redis_pool.disconnect()
        _redis_pool = None


class RedisCache:
    """Redis cache wrapper with convenient methods."""

    def __init__(self, redis_client: Redis):
        self.redis = redis_client

    async def get(
        self, key: str, default: Optional[T] = None
    ) -> Optional[T | str]:
        """
        Get a value from cache.

        Args:
            key: Cache key
            default: Default value if key not found

        Returns:
            Cached value or default
        """
        try:
            value = await self.redis.get(key)
            if value is None:
                return default
            return value
        except Exception as e:
            logger.warning(f"Redis get error: {e}")
            return default

    async def get_json(self, key: str, default: Optional[T] = None) -> Optional[T]:
        """
        Get a JSON value from cache.

        Args:
            key: Cache key
            default: Default value if key not found

        Returns:
            Cached JSON value or default
        """
        value = await self.get(key)
        if value is None:
            return default
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return default

    async def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None,
    ) -> bool:
        """
        Set a value in cache.

        Args:
            key: Cache key
            value: Value to cache (will be JSON serialized)
            ttl: Time to live in seconds (uses default if not specified)

        Returns:
            True if successful, False otherwise
        """
        try:
            if ttl is None:
                ttl = settings.redis_cache_ttl

            if isinstance(value, (dict, list)):
                value = json.dumps(value)

            await self.redis.setex(key, ttl, value)
            return True
        except Exception as e:
            logger.warning(f"Redis set error: {e}")
            return False

    async def delete(self, key: str) -> bool:
        """
        Delete a value from cache.

        Args:
            key: Cache key

        Returns:
            True if key was deleted, False otherwise
        """
        try:
            result = await self.redis.delete(key)
            return result > 0
        except Exception as e:
            logger.warning(f"Redis delete error: {e}")
            return False

    async def delete_pattern(self, pattern: str) -> int:
        """
        Delete all keys matching a pattern.

        Args:
            pattern: Key pattern (e.g., "user:*")

        Returns:
            Number of keys deleted
        """
        try:
            keys = []
            async for key in self.redis.scan_iter(match=pattern):
                keys.append(key)
            if keys:
                return await self.redis.delete(*keys)
            return 0
        except Exception as e:
            logger.warning(f"Redis delete_pattern error: {e}")
            return 0

    async def exists(self, key: str) -> bool:
        """
        Check if a key exists in cache.

        Args:
            key: Cache key

        Returns:
            True if key exists, False otherwise
        """
        try:
            result = await self.redis.exists(key)
            return result > 0
        except Exception as e:
            logger.warning(f"Redis exists error: {e}")
            return False

    async def expire(self, key: str, ttl: int) -> bool:
        """
        Set expiration time for a key.

        Args:
            key: Cache key
            ttl: Time to live in seconds

        Returns:
            True if successful, False otherwise
        """
        try:
            result = await self.redis.expire(key, ttl)
            return result > 0
        except Exception as e:
            logger.warning(f"Redis expire error: {e}")
            return False

    async def increment(self, key: str, amount: int = 1) -> Optional[int]:
        """
        Increment a counter.

        Args:
            key: Cache key
            amount: Amount to increment by

        Returns:
            New value or None if error
        """
        try:
            return await self.redis.incrby(key, amount)
        except Exception as e:
            logger.warning(f"Redis increment error: {e}")
            return None

    async def get_ttl(self, key: str) -> int:
        """
        Get remaining time to live for a key.

        Args:
            key: Cache key

        Returns:
            TTL in seconds, -1 if no expiry, -2 if key doesn't exist
        """
        try:
            return await self.redis.ttl(key)
        except Exception as e:
            logger.warning(f"Redis ttl error: {e}")
            return -2


async def get_cache() -> RedisCache:
    """
    Get a Redis cache instance.

    Returns:
        RedisCache instance
    """
    redis_client = await get_redis()
    return RedisCache(redis_client)


# Cache key generators
def user_cache_key(user_id: str) -> str:
    """Generate cache key for user data."""
    return f"user:{user_id}"


def subscription_cache_key(user_id: str) -> str:
    """Generate cache key for subscription data."""
    return f"subscription:{user_id}"


def property_cache_key(property_id: str) -> str:
    """Generate cache key for property data."""
    return f"property:{property_id}"


def alert_cache_key(alert_id: str) -> str:
    """Generate cache key for alert data."""
    return f"alert:{alert_id}"


def rate_limit_key(user_id: str, endpoint: str) -> str:
    """Generate cache key for rate limiting."""
    return f"rate_limit:{user_id}:{endpoint}"


def session_cache_key(session_id: str) -> str:
    """Generate cache key for session data."""
    return f"session:{session_id}"
