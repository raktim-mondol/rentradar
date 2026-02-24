"""
Comprehensive pytest configuration and fixtures for RentRadar testing.
"""
import asyncio
import os
from typing import AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

# Test database URL - use environment variable or default to test database
TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://test:test@localhost:5432/rentradar_test"
)

# Create test engine
test_engine = create_async_engine(
    TEST_DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
    future=True,
)

# Create test session factory
TestSessionLocal = sessionmaker(
    test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create test database session."""
    async with TestSessionLocal() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Create test HTTP client."""
    from app.main import app

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac


@pytest_asyncio.fixture
async def authenticated_client(client: AsyncClient) -> AsyncGenerator[AsyncClient, None]:
    """Create authenticated test client."""
    from app.core.security import create_access_token

    token = create_access_token(
        subject="test-user-id",
        additional_claims={"email": "test@example.com", "role": "user"},
    )

    client.headers.update({"Authorization": f"Bearer {token}"})
    yield client


@pytest_asyncio.fixture
async def admin_client(client: AsyncClient) -> AsyncGenerator[AsyncClient, None]:
    """Create admin authenticated test client."""
    from app.core.security import create_access_token

    token = create_access_token(
        subject="admin-user-id",
        additional_claims={"email": "admin@example.com", "role": "admin"},
    )

    client.headers.update({"Authorization": f"Bearer {token}"})
    yield client


# Mock data fixtures

@pytest.fixture
def mock_user_data() -> dict:
    """Mock user data for testing."""
    return {
        "email": "test@example.com",
        "password": "testpassword123",
        "full_name": "Test User",
        "phone": "+61412345678",
    }


@pytest.fixture
def mock_property_data() -> dict:
    """Mock property data for testing."""
    return {
        "address_line1": "123 Test Street",
        "suburb": "Sydney",
        "state": "NSW",
        "postcode": "2000",
        "property_type": "apartment",
        "bedrooms": 2,
        "bathrooms": 1,
        "parking_spaces": 1,
        "price": 600,
        "latitude": -33.8688,
        "longitude": 151.2093,
    }


@pytest.fixture
def mock_alert_data() -> dict:
    """Mock alert data for testing."""
    return {
        "name": "Test Alert",
        "alert_type": "new_listing",
        "suburbs": ["Sydney", "Melbourne"],
        "states": ["NSW", "VIC"],
        "min_bedrooms": 2,
        "max_price": 800,
    }


@pytest.fixture
def mock_subscription_data() -> dict:
    """Mock subscription data for testing."""
    return {
        "plan": "premium",
        "status": "active",
        "stripe_customer_id": "cus_test123",
        "stripe_subscription_id": "sub_test123",
    }


@pytest.fixture
def mock_suburb_data() -> dict:
    """Mock suburb data for testing."""
    return {
        "name": "Sydney",
        "state": "NSW",
        "postcode": "2000",
        "latitude": -33.8688,
        "longitude": 151.2093,
        "median_rent": 650,
        "yield_percentage": 4.5,
    }


# Mock fixtures

@pytest.fixture
def mock_redis():
    """Mock Redis client."""
    mock = AsyncMock()
    mock.get = AsyncMock(return_value=None)
    mock.set = AsyncMock(return_value=True)
    mock.delete = AsyncMock(return_value=True)
    mock.increment = AsyncMock(return_value=1)
    mock.expire = AsyncMock(return_value=True)
    mock.ping = AsyncMock(return_value=True)
    return mock


@pytest.fixture
def mock_sendgrid():
    """Mock SendGrid client."""
    mock = MagicMock()
    mock.send.return_value = MagicMock(status_code=202)
    return mock


@pytest.fixture
def mock_stripe():
    """Mock Stripe client."""
    mock = MagicMock()
    mock.Customer.create.return_value = MagicMock(id="cus_test123")
    mock.Subscription.create.return_value = MagicMock(id="sub_test123", status="active")
    mock.Webhook.construct_event.return_value = {"type": "customer.subscription.created"}
    return mock


@pytest.fixture
def mock_openai():
    """Mock OpenAI client."""
    mock = AsyncMock()
    mock.chat.completions.create.return_value = MagicMock(
        choices=[MagicMock(message=MagicMock(content="Test response"))]
    )
    return mock


# Helper fixtures

@pytest.fixture
def sample_users():
    """Sample user records for testing."""
    return [
        {
            "id": "550e8400-e29b-41d4-a716-446655440000",
            "email": "user1@example.com",
            "full_name": "User One",
            "is_active": True,
            "is_verified": True,
            "role": "user",
        },
        {
            "id": "550e8400-e29b-41d4-a716-446655440001",
            "email": "user2@example.com",
            "full_name": "User Two",
            "is_active": True,
            "is_verified": False,
            "role": "user",
        },
        {
            "id": "550e8400-e29b-41d4-a716-446655440002",
            "email": "admin@example.com",
            "full_name": "Admin User",
            "is_active": True,
            "is_verified": True,
            "role": "admin",
        },
    ]


@pytest.fixture
def sample_properties():
    """Sample property records for testing."""
    return [
        {
            "id": "prop001",
            "address_line1": "123 George Street",
            "suburb": "Sydney",
            "state": "NSW",
            "postcode": "2000",
            "property_type": "apartment",
            "bedrooms": 2,
            "bathrooms": 1,
            "parking_spaces": 1,
            "price": 650,
            "latitude": -33.8688,
            "longitude": 151.2093,
        },
        {
            "id": "prop002",
            "address_line1": "456 Collins Street",
            "suburb": "Melbourne",
            "state": "VIC",
            "postcode": "3000",
            "property_type": "house",
            "bedrooms": 3,
            "bathrooms": 2,
            "parking_spaces": 2,
            "price": 550,
            "latitude": -37.8136,
            "longitude": 144.9631,
        },
    ]


@pytest.fixture
def sample_suburbs():
    """Sample suburb records for testing."""
    return [
        {
            "id": "sub001",
            "name": "Sydney",
            "state": "NSW",
            "postcode": "2000",
            "latitude": -33.8688,
            "longitude": 151.2093,
            "median_rent": 650,
            "median_yield": 4.5,
            "vacancy_rate": 3.2,
            "population": 5312000,
        },
        {
            "id": "sub002",
            "name": "Melbourne",
            "state": "VIC",
            "postcode": "3000",
            "latitude": -37.8136,
            "longitude": 144.9631,
            "median_rent": 480,
            "median_yield": 4.8,
            "vacancy_rate": 2.8,
            "population": 5037000,
        },
    ]


# Performance testing fixtures

@pytest.fixture
def performance_thresholds():
    """Performance thresholds for testing."""
    return {
        "api_response_time_ms": 500,
        "db_query_time_ms": 100,
        "memory_usage_mb": 512,
        "concurrent_requests": 100,
    }


@pytest.fixture
def sample_etl_data():
    """Sample ETL data for testing."""
    return {
        "domain_listings": [
            {
                "id": "domain123",
                "address": "123 Test Street, Sydney NSW 2000",
                "price": 650,
                "bedrooms": 2,
                "bathrooms": 1,
                "parking": 1,
                "property_type": "Apartment",
                "latitude": -33.8688,
                "longitude": 151.2093,
                "url": "https://domain.com.au/property/domain123",
                "listed_date": "2024-01-15",
            }
        ],
        "abs_stats": [
            {
                "suburb": "Sydney",
                "state": "NSW",
                "vacancy_rate": 3.2,
                "median_rent": 650,
                "quarter": "2024-Q1",
            }
        ],
    }


@pytest.fixture
def sample_ml_features():
    """Sample ML features for testing."""
    return {
        "suburb": "Sydney",
        "state": "NSW",
        "bedrooms": 2,
        "bathrooms": 1,
        "parking_spaces": 1,
        "property_type": "apartment",
        "distance_to_cbd_km": 5.2,
        "vacancy_rate": 3.2,
        "median_area_rent": 650,
        "population": 5312000,
        "unemployment_rate": 4.5,
    }
