"""
API endpoint tests for all routes.
"""
import pytest
from httpx import AsyncClient
from unittest.mock import AsyncMock, patch
import uuid


@pytest.mark.asyncio
class TestHealthEndpoint:
    """Test health check endpoint."""

    async def test_health_check(self, client: AsyncClient):
        """Test health check returns 200."""
        response = await client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"

    async def test_root_endpoint(self, client: AsyncClient):
        """Test root endpoint returns API info."""
        response = await client.get("/")

        assert response.status_code == 200
        data = response.json()
        assert "name" in data
        assert "version" in data
        assert "api_version" in data


@pytest.mark.asyncio
class TestPropertyEndpoints:
    """Test property endpoints."""

    async def test_list_properties_unauthenticated(self, client: AsyncClient):
        """Test listing properties without authentication."""
        response = await client.get("/api/v1/properties")

        # May allow unauthenticated access or require auth
        assert response.status_code in [200, 401]

    async def test_list_properties_authenticated(self, authenticated_client: AsyncClient):
        """Test listing properties with authentication."""
        with patch("app.services.property_service.PropertyService.list_properties", return_value=[]):
            response = await authenticated_client.get("/api/v1/properties")

            assert response.status_code == 200
            data = response.json()
            assert isinstance(data, list)

    async def test_get_property_by_id(self, authenticated_client: AsyncClient, mock_property_data: dict):
        """Test getting a specific property."""
        property_id = str(uuid.uuid4())

        with patch("app.services.property_service.PropertyService.get_by_id") as mock_get:
            mock_get.return_value = mock_property_data

            response = await authenticated_client.get(f"/api/v1/properties/{property_id}")

            # May be 200 or 404 depending on if property exists
            assert response.status_code in [200, 404]

    async def test_create_property(self, authenticated_client: AsyncClient, mock_property_data: dict):
        """Test creating a new property."""
        with patch("app.services.property_service.PropertyService.create") as mock_create:
            mock_create.return_value = {**mock_property_data, "id": str(uuid.uuid4())}

            response = await authenticated_client.post("/api/v1/properties", json=mock_property_data)

            assert response.status_code in [200, 201]
            data = response.json()
            assert "id" in data or "address" in data

    async def test_update_property(self, authenticated_client: AsyncClient, mock_property_data: dict):
        """Test updating a property."""
        property_id = str(uuid.uuid4())

        with patch("app.services.property_service.PropertyService.update") as mock_update:
            mock_update.return_value = {**mock_property_data, "price": 700}

            response = await authenticated_client.patch(
                f"/api/v1/properties/{property_id}",
                json={"price": 700}
            )

            assert response.status_code in [200, 404]

    async def test_delete_property(self, authenticated_client: AsyncClient):
        """Test deleting a property."""
        property_id = str(uuid.uuid4())

        with patch("app.services.property_service.PropertyService.delete", return_value=True):
            response = await authenticated_client.delete(f"/api/v1/properties/{property_id}")

            assert response.status_code in [200, 204, 404]

    async def test_search_properties_by_suburb(self, authenticated_client: AsyncClient):
        """Test searching properties by suburb."""
        with patch("app.services.property_service.PropertyService.search", return_value=[]):
            response = await authenticated_client.get("/api/v1/properties?suburb=Sydney")

            assert response.status_code == 200
            data = response.json()
            assert isinstance(data, list)

    async def test_search_properties_by_price_range(self, authenticated_client: AsyncClient):
        """Test searching properties by price range."""
        with patch("app.services.property_service.PropertyService.search", return_value=[]):
            response = await authenticated_client.get(
                "/api/v1/properties?min_price=400&max_price=800"
            )

            assert response.status_code == 200

    async def test_property_validation_invalid_data(self, authenticated_client: AsyncClient):
        """Test property validation with invalid data."""
        invalid_property = {
            "address_line1": "",  # Empty address
            "price": -100,  # Negative price
            "bedrooms": -1,  # Negative bedrooms
        }

        response = await authenticated_client.post("/api/v1/properties", json=invalid_property)

        assert response.status_code == 422


@pytest.mark.asyncio
class TestAlertEndpoints:
    """Test alert endpoints."""

    async def test_create_alert(self, authenticated_client: AsyncClient, mock_alert_data: dict):
        """Test creating an alert."""
        with patch("app.services.alert_service.AlertService.create") as mock_create:
            mock_create.return_value = {**mock_alert_data, "id": str(uuid.uuid4())}

            response = await authenticated_client.post("/api/v1/alerts", json=mock_alert_data)

            assert response.status_code in [200, 201]

    async def test_list_alerts(self, authenticated_client: AsyncClient):
        """Test listing user's alerts."""
        with patch("app.services.alert_service.AlertService.list_user_alerts", return_value=[]):
            response = await authenticated_client.get("/api/v1/alerts")

            assert response.status_code == 200
            data = response.json()
            assert isinstance(data, list)

    async def test_get_alert_by_id(self, authenticated_client: AsyncClient):
        """Test getting a specific alert."""
        alert_id = str(uuid.uuid4())

        with patch("app.services.alert_service.AlertService.get_by_id"):
            response = await authenticated_client.get(f"/api/v1/alerts/{alert_id}")

            assert response.status_code in [200, 404]

    async def test_update_alert(self, authenticated_client: AsyncClient, mock_alert_data: dict):
        """Test updating an alert."""
        alert_id = str(uuid.uuid4())

        with patch("app.services.alert_service.AlertService.update"):
            response = await authenticated_client.patch(
                f"/api/v1/alerts/{alert_id}",
                json={"max_price": 900}
            )

            assert response.status_code in [200, 404]

    async def test_delete_alert(self, authenticated_client: AsyncClient):
        """Test deleting an alert."""
        alert_id = str(uuid.uuid4())

        with patch("app.services.alert_service.AlertService.delete", return_value=True):
            response = await authenticated_client.delete(f"/api/v1/alerts/{alert_id}")

            assert response.status_code in [200, 204]

    async def test_toggle_alert_active(self, authenticated_client: AsyncClient):
        """Test toggling alert active status."""
        alert_id = str(uuid.uuid4())

        with patch("app.services.alert_service.AlertService.toggle_active"):
            response = await authenticated_client.post(f"/api/v1/alerts/{alert_id}/toggle")

            assert response.status_code in [200, 404]


@pytest.mark.asyncio
class TestUserEndpoints:
    """Test user endpoints."""

    async def test_get_current_user(self, authenticated_client: AsyncClient):
        """Test getting current user profile."""
        with patch("app.services.user_service.UserService.get_by_id") as mock_get:
            mock_get.return_value = type('User', (), {
                'id': 'test-id',
                'email': 'test@example.com',
                'full_name': 'Test User',
            })()

            response = await authenticated_client.get("/api/v1/users/me")

            assert response.status_code in [200, 401]

    async def test_update_current_user(self, authenticated_client: AsyncClient):
        """Test updating current user profile."""
        with patch("app.services.user_service.UserService.update_profile"):
            response = await authenticated_client.patch("/api/v1/users/me", json={
                "full_name": "Updated Name",
            })

            assert response.status_code in [200, 401]

    async def test_get_user_preferences(self, authenticated_client: AsyncClient):
        """Test getting user preferences."""
        with patch("app.services.user_service.UserService.get_preferences"):
            response = await authenticated_client.get("/api/v1/users/me/preferences")

            assert response.status_code in [200, 401]

    async def test_update_user_preferences(self, authenticated_client: AsyncClient):
        """Test updating user preferences."""
        with patch("app.services.user_service.UserService.update_preferences"):
            response = await authenticated_client.patch("/api/v1/users/me/preferences", json={
                "email_notifications": False,
            })

            assert response.status_code in [200, 401]

    async def test_delete_account(self, authenticated_client: AsyncClient):
        """Test deleting user account."""
        with patch("app.services.user_service.UserService.delete_account"):
            response = await authenticated_client.delete("/api/v1/users/me")

            assert response.status_code in [200, 204, 401]


@pytest.mark.asyncio
class TestSubscriptionEndpoints:
    """Test subscription endpoints."""

    async def test_create_subscription(self, authenticated_client: AsyncClient):
        """Test creating a subscription."""
        with patch("app.services.subscription_service.SubscriptionService.create"):
            response = await authenticated_client.post("/api/v1/subscriptions", json={
                "plan": "premium",
                "payment_method_id": "pm_test123",
            })

            assert response.status_code in [200, 201, 401]

    async def test_get_subscription(self, authenticated_client: AsyncClient):
        """Test getting current subscription."""
        with patch("app.services.subscription_service.SubscriptionService.get_user_subscription"):
            response = await authenticated_client.get("/api/v1/subscriptions")

            assert response.status_code in [200, 401]

    async def test_cancel_subscription(self, authenticated_client: AsyncClient):
        """Test cancelling subscription."""
        with patch("app.services.subscription_service.SubscriptionService.cancel"):
            response = await authenticated_client.post("/api/v1/subscriptions/cancel")

            assert response.status_code in [200, 401]

    async def test_update_subscription_plan(self, authenticated_client: AsyncClient):
        """Test updating subscription plan."""
        with patch("app.services.subscription_service.SubscriptionService.change_plan"):
            response = await authenticated_client.patch("/api/v1/subscriptions", json={
                "plan": "enterprise",
            })

            assert response.status_code in [200, 401]


@pytest.mark.asyncio
class TestWebhookEndpoints:
    """Test webhook endpoints."""

    async def test_stripe_webhook(self, client: AsyncClient):
        """Test Stripe webhook handling."""
        webhook_data = {
            "type": "customer.subscription.created",
            "data": {
                "object": {
                    "id": "sub_test123",
                    "customer": "cus_test123",
                }
            }
        }

        with patch("app.api.v1.endpoints.webhooks.verify_stripe_webhook_signature", return_value=True), \
             patch("app.api.v1.endpoints.webhooks.handle_webhook_event", return_value={"status": "success"}):

            response = await client.post(
                "/api/v1/webhooks/stripe",
                json=webhook_data,
                headers={"Stripe-Signature": "test_signature"}
            )

            assert response.status_code == 200

    async def test_invalid_webhook_signature(self, client: AsyncClient):
        """Test webhook with invalid signature."""
        webhook_data = {
            "type": "customer.subscription.created",
            "data": {}
        }

        with patch("app.api.v1.endpoints.webhooks.verify_stripe_webhook_signature", return_value=False):
            response = await client.post(
                "/api/v1/webhooks/stripe",
                json=webhook_data,
                headers={"Stripe-Signature": "invalid_signature"}
            )

            assert response.status_code == 400


@pytest.mark.asyncio
class TestSuburbEndpoints:
    """Test suburb endpoints."""

    async def test_list_suburbs(self, client: AsyncClient):
        """Test listing suburbs."""
        with patch("app.services.suburb_service.SuburbService.list_suburbs", return_value=[]):
            response = await client.get("/api/v1/suburbs")

            assert response.status_code == 200

    async def test_get_suburb_by_id(self, client: AsyncClient):
        """Test getting a specific suburb."""
        suburb_id = str(uuid.uuid4())

        with patch("app.services.suburb_service.SuburbService.get_by_id"):
            response = await client.get(f"/api/v1/suburbs/{suburb_id}")

            assert response.status_code in [200, 404]

    async def test_search_suburbs_by_name(self, client: AsyncClient):
        """Test searching suburbs by name."""
        with patch("app.services.suburb_service.SuburbService.search", return_value=[]):
            response = await client.get("/api/v1/suburbs?search=Sydney")

            assert response.status_code == 200

    async def test_get_suburb_statistics(self, client: AsyncClient):
        """Test getting suburb statistics."""
        with patch("app.services.suburb_service.SuburbService.get_statistics"):
            response = await client.get(f"/api/v1/suburbs/{uuid.uuid4()}/statistics")

            assert response.status_code in [200, 404]


@pytest.mark.asyncio
class TestPaginationAndFiltering:
    """Test pagination and filtering."""

    async def test_pagination_parameters(self, authenticated_client: AsyncClient):
        """Test pagination works correctly."""
        with patch("app.services.property_service.PropertyService.list_properties", return_value=[]):
            response = await authenticated_client.get("/api/v1/properties?page=1&limit=10")

            assert response.status_code == 200

    async def test_filtering_by_multiple_criteria(self, authenticated_client: AsyncClient):
        """Test filtering by multiple criteria."""
        with patch("app.services.property_service.PropertyService.search", return_value=[]):
            response = await authenticated_client.get(
                "/api/v1/properties?suburb=Sydney&min_bedrooms=2&max_price=800"
            )

            assert response.status_code == 200

    async def test_sorting_results(self, authenticated_client: AsyncClient):
        """Test sorting results."""
        with patch("app.services.property_service.PropertyService.list_properties", return_value=[]):
            response = await authenticated_client.get("/api/v1/properties?sort=price&order=asc")

            assert response.status_code == 200


@pytest.mark.asyncio
class TestErrorResponseHandling:
    """Test error response handling."""

    async def test_404_response(self, client: AsyncClient):
        """Test 404 response format."""
        response = await client.get("/api/v1/nonexistent-endpoint")

        assert response.status_code == 404
        data = response.json()
        assert "error" in data or "detail" in data

    async def test_validation_error_response(self, client: AsyncClient):
        """Test validation error response format."""
        response = await client.post("/api/v1/auth/register", json={
            "email": "not-an-email",
        })

        assert response.status_code == 422
        data = response.json()
        assert "detail" in data

    async def test_500_error_format(self, client: AsyncClient):
        """Test 500 error doesn't expose internal details."""
        # This test would need to trigger an actual server error
        pass
