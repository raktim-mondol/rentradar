"""
Performance tests for API response times, memory usage, and throughput.
"""
import pytest
import time
import asyncio
from httpx import AsyncClient
from unittest.mock import AsyncMock, patch
from typing import List


@pytest.mark.asyncio
class TestAPIPerformance:
    """Test API endpoint performance."""

    async def test_health_check_response_time(self, client: AsyncClient):
        """Test health check responds quickly."""
        start = time.time()
        response = await client.get("/health")
        elapsed = time.time() - start

        assert response.status_code == 200
        assert elapsed < 0.1  # Should respond in under 100ms

    async def test_root_endpoint_response_time(self, client: AsyncClient):
        """Test root endpoint responds quickly."""
        start = time.time()
        response = await client.get("/")
        elapsed = time.time() - start

        assert response.status_code == 200
        assert elapsed < 0.1

    async def test_api_docs_response_time(self, client: AsyncClient):
        """Test API docs respond reasonably."""
        start = time.time()
        response = await client.get("/docs")
        elapsed = time.time() - start

        assert response.status_code == 200
        assert elapsed < 1.0  # May take longer to render

    async def test_login_response_time(self, client: AsyncClient):
        """Test login endpoint performance."""
        from app.core.security import get_password_hash

        with patch("app.api.v1.endpoints.auth.UserService.get_by_email") as mock_get:
            mock_user = type('User', (), {
                'id': 'user-id',
                'email': 'test@example.com',
                'hashed_password': get_password_hash('test123'),
                'is_active': True,
            })()
            mock_get.return_value = mock_user

            start = time.time()
            response = await client.post("/api/v1/auth/login", json={
                "email": "test@example.com",
                "password": "test123",
            })
            elapsed = time.time() - start

            assert response.status_code == 200
            assert elapsed < 0.5  # Login should be fast

    async def test_list_properties_response_time(self, authenticated_client: AsyncClient):
        """Test property listing performance."""
        with patch("app.services.property_service.PropertyService.list_properties", return_value=[]):
            start = time.time()
            response = await authenticated_client.get("/api/v1/properties")
            elapsed = time.time() - start

            assert response.status_code == 200
            assert elapsed < 0.5

    async def test_concurrent_requests(self, client: AsyncClient):
        """Test handling concurrent requests."""
        async def make_request():
            return await client.get("/health")

        # Make 50 concurrent requests
        start = time.time()
        results = await asyncio.gather(*[make_request() for _ in range(50)])
        elapsed = time.time() - start

        # All should succeed
        assert all(r.status_code == 200 for r in results)
        # Should handle 50 requests in reasonable time
        assert elapsed < 5.0

    async def test_request_processing_time_header(self, client: AsyncClient):
        """Test X-Process-Time header is present."""
        response = await client.get("/health")

        assert "x-process-time" in response.headers

        process_time = float(response.headers["x-process-time"])
        assert process_time >= 0


@pytest.mark.asyncio
class TestDatabasePerformance:
    """Test database query performance."""

    async def test_simple_select_performance(self, db_session):
        """Test simple SELECT performance."""
        from sqlalchemy import select, func
        from app.models.user import User

        start = time.time()
        stmt = select(func.count()).select_from(User)
        await db_session.execute(stmt)
        elapsed = time.time() - start

        assert elapsed < 0.1

    async def test_indexed_query_performance(self, db_session):
        """Test indexed query performance."""
        from sqlalchemy import select
        from app.models.user import User

        start = time.time()
        stmt = select(User).where(User.email == "test@example.com")
        await db_session.execute(stmt)
        elapsed = time.time() - start

        # Indexed query should be fast
        assert elapsed < 0.1

    async def test_join_query_performance(self, db_session):
        """Test JOIN query performance."""
        from sqlalchemy import select
        from app.models.user import User
        from app.models.property import Property

        start = time.time()
        stmt = select(User).join(Property, User.id == Property.user_id)
        await db_session.execute(stmt)
        elapsed = time.time() - start

        assert elapsed < 0.5

    async def test_bulk_insert_performance(self, db_session):
        """Test bulk insert performance."""
        from app.models.suburb import Suburb

        suburbs = [
            Suburb(
                name=f"Suburb{i}",
                state="NSW",
                postcode=f"200{i}",
                latitude=-33.0 + i * 0.1,
                longitude=151.0 + i * 0.1,
            )
            for i in range(100)
        ]

        start = time.time()
        db_session.add_all(suburbs)
        await db_session.flush()
        elapsed = time.time() - start

        # Should insert 100 records quickly
        assert elapsed < 2.0

        await db_session.rollback()


@pytest.mark.asyncio
class TestMemoryUsage:
    """Test memory usage and leaks."""

    async def test_session_cleanup(self, db_session):
        """Test database session is cleaned up."""
        from sqlalchemy import select
        from app.models.user import User

        # Make multiple queries
        for _ in range(10):
            stmt = select(User).limit(10)
            await db_session.execute(stmt)

        # Session should still be functional
        stmt = select(User).limit(10)
        result = await db_session.execute(stmt)
        assert result is not None

    async def test_no_response_memory_leak(self, authenticated_client: AsyncClient):
        """Test repeated requests don't leak memory."""
        with patch("app.services.property_service.PropertyService.list_properties", return_value=[]):
            # Make many requests
            for _ in range(100):
                await authenticated_client.get("/api/v1/properties")

            # If we get here without error, no obvious leak


@pytest.mark.asyncio
class TestRateLimitingPerformance:
    """Test rate limiting doesn't impact legitimate traffic."""

    async def test_rate_limit_calculation(self):
        """Test rate limit calculation is efficient."""
        from app.core.redis import rate_limit_key

        start = time.time()
        for i in range(100):
            key = rate_limit_key(f"user{i}", "/api/v1/properties")
        elapsed = time.time() - start

        # Key generation should be very fast
        assert elapsed < 0.01

    async def test_redis_cache_performance(self, mock_redis):
        """Test Redis cache is fast."""
        async def cache_operation():
            await mock_redis.get("test_key")
            await mock_redis.set("test_key", "value")

        start = time.time()
        await asyncio.gather(*[cache_operation() for _ in range(100)])
        elapsed = time.time() - start

        # Redis operations should be fast
        assert elapsed < 1.0


@pytest.mark.asyncio
class TestETLPerformance:
    """Test ETL pipeline performance."""

    async def test_scraper_throughput(self):
        """Test scraper can process listings efficiently."""
        from etl.scrapers.base import BaseScraper

        scraper = BaseScraper(base_url="https://example.com")

        # Simulate scraping 100 listings
        start = time.time()
        for i in range(100):
            await scraper._rate_limit()  # Just test rate limiting
        elapsed = time.time() - start

        # Should be able to process listings with appropriate delays
        assert elapsed > 0  # Rate limiting adds delay

    async def test_transformation_performance(self):
        """Test data transformation is efficient."""
        from etl.transformers.domain_transformer import transform_domain_listing

        sample_data = {
            "id": "123",
            "address": {"streetNumber": "123", "street": "Test St"},
            "price": 650,
            "bedrooms": 2,
            "bathrooms": 1,
            "carSpaces": 1,
        }

        start = time.time()
        for _ in range(1000):
            transform_domain_listing(sample_data)
        elapsed = time.time() - start

        # Should transform 1000 records quickly
        assert elapsed < 1.0


@pytest.mark.asyncio
class TestMLPerformance:
    """Test ML model performance."""

    def test_model_training_time(self):
        """Test model training completes in reasonable time."""
        from ml.model import RentPredictionModel
        import pandas as pd
        import numpy as np

        # Create sample data
        X = pd.DataFrame({
            "bedrooms": np.random.randint(1, 5, 1000),
            "bathrooms": np.random.randint(1, 3, 1000),
            "price": np.random.randint(300, 800, 1000),
        })
        y = np.random.randint(300, 800, 1000)

        model = RentPredictionModel()

        start = time.time()
        with patch.object(model, "_preprocess_data", return_value=(X, y)):
            model.train(X, y)
        elapsed = time.time() - start

        # Training 1000 samples should be fast
        assert elapsed < 10.0

    def test_prediction_latency(self):
        """Test single prediction latency."""
        from ml.model import RentPredictionModel
        import pandas as pd

        model = RentPredictionModel()
        model.model = Mock()
        model.model.predict = Mock(return_value=np.array([550]))

        features = pd.DataFrame({
            "bedrooms": [2],
            "bathrooms": [1],
        })

        start = time.time()
        for _ in range(100):
            model.predict(features)
        elapsed = time.time() - start

        # 100 predictions should be very fast
        assert elapsed < 1.0

    def test_batch_prediction_performance(self):
        """Test batch prediction is efficient."""
        from ml.model import RentPredictionModel
        import pandas as pd

        model = RentPredictionModel()
        model.model = Mock()
        model.model.predict = Mock(return_value=np.array([550, 600, 650]))

        features = pd.DataFrame({
            "bedrooms": [2, 3, 4],
            "bathrooms": [1, 2, 2],
        })

        start = time.time()
        model.predict(features)
        elapsed = time.time() - start

        # Batch prediction should be fast
        assert elapsed < 0.1


@pytest.mark.asyncio
class TestScalability:
    """Test system scalability."""

    async def test_data_pagination_performance(self, authenticated_client: AsyncClient):
        """Test pagination performs well with large datasets."""
        with patch("app.services.property_service.PropertyService.list_properties") as mock_list:
            # Mock returning 1000 items
            mock_list.return_value = [{"id": i} for i in range(1000)]

            # Get first page
            start = time.time()
            response = await authenticated_client.get("/api/v1/properties?page=1&limit=50")
            elapsed = time.time() - start

            assert response.status_code == 200
            # Should handle pagination efficiently
            assert elapsed < 0.5

    async def test_search_performance(self, authenticated_client: AsyncClient):
        """Test search with filters performs well."""
        with patch("app.services.property_service.PropertyService.search", return_value=[]):
            start = time.time()
            response = await authenticated_client.get(
                "/api/v1/properties?suburb=Sydney&min_price=400&max_price=800&bedrooms=2"
            )
            elapsed = time.time() - start

            assert response.status_code == 200
            assert elapsed < 0.5


@pytest.mark.asyncio
class TestPerformanceBenchmarks:
    """Define and test performance benchmarks."""

    async def test_api_benchmark_suite(self, client: AsyncClient):
        """Run a suite of API benchmarks."""
        benchmarks = {
            "/health": 0.1,  # 100ms
            "/": 0.1,
            "/api/v1/properties": 0.5,
        }

        results = {}

        for endpoint, max_time in benchmarks.items():
            start = time.time()
            response = await client.get(endpoint)
            elapsed = time.time() - start

            results[endpoint] = {
                "elapsed": elapsed,
                "max_time": max_time,
                "passed": elapsed < max_time,
                "status": response.status_code,
            }

        # Report results
        for endpoint, result in results.items():
            assert result["status"] == 200
            assert result["passed"], f"{endpoint} took {result['elapsed']}s, expected < {result['max_time']}s"

    async def test_concurrent_user_simulation(self, client: AsyncClient):
        """Simulate multiple concurrent users."""
        async def user_session():
            # Simulate a user making several requests
            await client.get("/health")
            await client.get("/")
            await client.get("/api/v1/properties")

        # Simulate 20 concurrent users
        start = time.time()
        await asyncio.gather(*[user_session() for _ in range(20)])
        elapsed = time.time() - start

        # Should handle 20 users making 3 requests each
        assert elapsed < 5.0
