"""
Model tests for SQLAlchemy models.
"""
import pytest
from datetime import datetime, timezone
from unittest.mock import Mock
import uuid


@pytest.mark.asyncio
class TestUserModel:
    """Test User model."""

    def test_user_creation(self):
        """Test creating a user."""
        from app.models.user import User, UserRole

        user = User(
            email="test@example.com",
            hashed_password="hashed",
            full_name="Test User",
            role=UserRole.USER,
        )

        assert user.email == "test@example.com"
        assert user.hashed_password == "hashed"
        assert user.full_name == "Test User"
        assert user.role == UserRole.USER
        assert user.is_active is True
        assert user.is_verified is False
        assert user.is_superuser is False

    def test_user_admin_check(self):
        """Test user admin property."""
        from app.models.user import User, UserRole

        user = User(email="admin@example.com", role=UserRole.ADMIN)
        assert user.is_admin is True

        user.role = UserRole.USER
        assert user.is_admin is False

        user.is_superuser = True
        assert user.is_admin is True

    def test_user_repr(self):
        """Test user string representation."""
        from app.models.user import User

        user = User(email="test@example.com")
        assert str(user) == "<User test@example.com>"

    def test_user_preference_creation(self):
        """Test creating user preferences."""
        from app.models.user import UserPreference

        prefs = UserPreference(
            user_id=uuid.uuid4(),
            email_notifications=True,
            default_search_radius_km=10,
        )

        assert prefs.email_notifications is True
        assert prefs.default_search_radius_km == 10
        assert prefs.currency == "AUD"
        assert prefs.measurement_system == "metric"


@pytest.mark.asyncio
class TestPropertyModel:
    """Test Property model."""

    def test_property_creation(self):
        """Test creating a property."""
        from app.models.property import Property, PropertyType

        property = Property(
            address_line1="123 Test Street",
            suburb="Sydney",
            state="NSW",
            postcode="2000",
            property_type=PropertyType.APARTMENT,
            bedrooms=2,
            bathrooms=1,
            parking_spaces=1,
            price=600,
        )

        assert property.address_line1 == "123 Test Street"
        assert property.suburb == "Sydney"
        assert property.state == "NSW"
        assert property.property_type == PropertyType.APARTMENT
        assert property.bedrooms == 2

    def test_property_enum_types(self):
        """Test property type enums."""
        from app.models.property import PropertyType

        assert PropertyType.APARTMENT == "apartment"
        assert PropertyType.HOUSE == "house"
        assert PropertyType.TOWNHOUSE == "townhouse"
        assert PropertyType.STUDIO == "studio"


@pytest.mark.asyncio
class TestAlertModel:
    """Test Alert model."""

    def test_alert_creation(self):
        """Test creating an alert."""
        from app.models.alert import Alert, AlertType

        alert = Alert(
            user_id=uuid.uuid4(),
            name="Test Alert",
            alert_type=AlertType.NEW_LISTING,
            suburbs=["Sydney", "Melbourne"],
            states=["NSW", "VIC"],
            min_bedrooms=2,
            max_price=800,
        )

        assert alert.name == "Test Alert"
        assert alert.alert_type == AlertType.NEW_LISTING
        assert "Sydney" in alert.suburbs
        assert alert.min_bedrooms == 2

    def test_alert_enum_types(self):
        """Test alert type enums."""
        from app.models.alert import AlertType

        assert AlertType.NEW_LISTING == "new_listing"
        assert AlertType.PRICE_CHANGE == "price_change"
        assert AlertType.VACANCY_CHANGE == "vacancy_change"


@pytest.mark.asyncio
class TestSubscriptionModel:
    """Test Subscription model."""

    def test_subscription_creation(self):
        """Test creating a subscription."""
        from app.models.subscription import Subscription, SubscriptionPlan, SubscriptionStatus

        subscription = Subscription(
            user_id=uuid.uuid4(),
            plan=SubscriptionPlan.PREMIUM,
            status=SubscriptionStatus.ACTIVE,
            stripe_customer_id="cus_test123",
            stripe_subscription_id="sub_test123",
        )

        assert subscription.plan == SubscriptionPlan.PREMIUM
        assert subscription.status == SubscriptionStatus.ACTIVE
        assert subscription.stripe_customer_id == "cus_test123"

    def test_subscription_enum_types(self):
        """Test subscription enums."""
        from app.models.subscription import SubscriptionPlan, SubscriptionStatus

        assert SubscriptionPlan.FREE == "free"
        assert SubscriptionPlan.PREMIUM == "premium"
        assert SubscriptionPlan.ENTERPRISE == "enterprise"

        assert SubscriptionStatus.ACTIVE == "active"
        assert SubscriptionStatus.CANCELLED == "cancelled"
        assert SubscriptionStatus.PAST_DUE == "past_due"


@pytest.mark.asyncio
class TestSuburbModel:
    """Test Suburb model."""

    def test_suburb_creation(self):
        """Test creating a suburb."""
        from app.models.suburb import Suburb

        suburb = Suburb(
            name="Sydney",
            state="NSW",
            postcode="2000",
            latitude=-33.8688,
            longitude=151.2093,
            median_rent=650,
        )

        assert suburb.name == "Sydney"
        assert suburb.state == "NSW"
        assert suburb.latitude == -33.8688
        assert suburb.longitude == 151.2093
        assert suburb.median_rent == 650


@pytest.mark.asyncio
class TestForecastModel:
    """Test Forecast model."""

    def test_forecast_creation(self):
        """Test creating a forecast."""
        from app.models.forecast import Forecast

        forecast = Forecast(
            suburb_id=uuid.uuid4(),
            forecast_date=datetime.now(timezone.utc),
            forecast_period_months=12,
            predicted_rent_change=5.2,
            confidence_lower=3.1,
            confidence_upper=7.3,
        )

        assert forecast.predicted_rent_change == 5.2
        assert forecast.confidence_lower == 3.1
        assert forecast.confidence_upper == 7.3


@pytest.mark.asyncio
class TestAPIKeyModel:
    """Test API Key model."""

    def test_api_key_creation(self):
        """Test creating an API key."""
        from app.models.api_key import APIKey

        api_key = APIKey(
            user_id=uuid.uuid4(),
            name="Test Key",
            key_hash="hashed_key",
            is_active=True,
        )

        assert api_key.name == "Test Key"
        assert api_key.key_hash == "hashed_key"
        assert api_key.is_active is True

    def test_api_key_last_used(self):
        """Test API key last used tracking."""
        from app.models.api_key import APIKey

        api_key = APIKey(
            user_id=uuid.uuid4(),
            name="Test Key",
            key_hash="hashed_key",
        )

        # Initially None
        assert api_key.last_used_at is None

        # Update last used
        api_key.last_used_at = datetime.now(timezone.utc)
        assert api_key.last_used_at is not None


@pytest.mark.asyncio
class TestBillingEventModel:
    """Test Billing Event model."""

    def test_billing_event_creation(self):
        """Test creating a billing event."""
        from app.models.billing_event import BillingEvent, BillingEventType

        event = BillingEvent(
            user_id=uuid.uuid4(),
            subscription_id=uuid.uuid4(),
            event_type=BillingEventType.PAYMENT_SUCCESS,
            amount=29.99,
            currency="AUD",
            stripe_invoice_id="in_test123",
        )

        assert event.event_type == BillingEventType.PAYMENT_SUCCESS
        assert event.amount == 29.99
        assert event.currency == "AUD"


@pytest.mark.asyncio
class TestInvestorWatchlistModel:
    """Test Investor Watchlist model."""

    def test_watchlist_creation(self):
        """Test creating a watchlist item."""
        from app.models.investor_watchlist import InvestorWatchlist

        item = InvestorWatchlist(
            user_id=uuid.uuid4(),
            suburb_id=uuid.uuid4(),
            target_price=500000,
            target_yield=5.0,
            notes="Good investment opportunity",
        )

        assert item.target_price == 500000
        assert item.target_yield == 5.0
        assert item.notes == "Good investment opportunity"


@pytest.mark.asyncio
class TestYieldDataModel:
    """Test Yield Data model."""

    def test_yield_data_creation(self):
        """Test creating yield data."""
        from app.models.yield_data import YieldData

        yield_data = YieldData(
            suburb_id=uuid.uuid4(),
            year=2024,
            month=1,
            gross_yield_percentage=4.5,
            median_property_value=750000,
            median_weekly_rent=650,
        )

        assert yield_data.gross_yield_percentage == 4.5
        assert yield_data.median_property_value == 750000
        assert yield_data.median_weekly_rent == 650


@pytest.mark.asyncio
class TestVacancyRateModel:
    """Test Vacancy Rate model."""

    def test_vacancy_rate_creation(self):
        """Test creating vacancy rate data."""
        from app.models.vacancy_rate import VacancyRate

        vacancy = VacancyRate(
            suburb_id=uuid.uuid4(),
            year=2024,
            month=1,
            vacancy_rate_percentage=3.2,
            total_rental_properties=5000,
            vacant_properties=160,
        )

        assert vacancy.vacancy_rate_percentage == 3.2
        assert vacancy.total_rental_properties == 5000
        assert vacancy.vacant_properties == 160


@pytest.mark.asyncio
class TestHistoricalRentDataModel:
    """Test Historical Rent Data model."""

    def test_historical_rent_creation(self):
        """Test creating historical rent data."""
        from app.models.historical_rent_data import HistoricalRentData

        data = HistoricalRentData(
            suburb_id=uuid.uuid4(),
            year=2024,
            month=1,
            property_type="apartment",
            bedrooms=2,
            median_weekly_rent=650,
            mean_weekly_rent=630,
            percentile_25=550,
            percentile_75=750,
        )

        assert data.median_weekly_rent == 650
        assert data.mean_weekly_rent == 630
        assert data.percentile_25 == 550
        assert data.percentile_75 == 750


@pytest.mark.asyncio
class TestAppraisalModel:
    """Test Property Appraisal model."""

    def test_appraisal_creation(self):
        """Test creating a property appraisal."""
        from app.models.appraisal import Appraisal

        appraisal = Appraisal(
            property_id=uuid.uuid4(),
            appraised_value=650000,
            confidence_score=85,
            low_estimate=600000,
            high_estimate=700000,
            methodology="comparable_sales",
        )

        assert appraisal.appraised_value == 650000
        assert appraisal.confidence_score == 85
        assert appraisal.low_estimate == 600000
        assert appraisal.high_estimate == 700000
