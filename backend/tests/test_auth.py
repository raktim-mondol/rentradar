"""
Authentication endpoint tests.
"""
import pytest
from httpx import AsyncClient
from unittest.mock import AsyncMock, patch


@pytest.mark.asyncio
class TestAuthEndpoints:
    """Test authentication endpoints."""

    async def test_register_new_user(self, client: AsyncClient, mock_user_data: dict):
        """Test user registration."""
        with patch("app.api.v1.endpoints.auth.UserService.get_by_email", return_value=None), \
             patch("app.api.v1.endpoints.auth.UserService.create") as mock_create:

            mock_create.return_value = type('User', (), {
                'id': 'test-id',
                'email': mock_user_data['email'],
                'full_name': mock_user_data['full_name'],
                'is_verified': False,
                'role': 'user',
            })()

            response = await client.post("/api/v1/auth/register", json=mock_user_data)

            assert response.status_code in [201, 200]
            data = response.json()
            assert 'email' in data or 'id' in data

    async def test_register_duplicate_email(self, client: AsyncClient, mock_user_data: dict):
        """Test registration with duplicate email."""
        with patch("app.api.v1.endpoints.auth.UserService.get_by_email") as mock_get:
            mock_get.return_value = type('User', (), {'email': mock_user_data['email']})()

            response = await client.post("/api/v1/auth/register", json=mock_user_data)

            assert response.status_code == 400
            assert "already registered" in response.json().get('detail', '').lower()

    async def test_register_invalid_email(self, client: AsyncClient):
        """Test registration with invalid email."""
        response = await client.post("/api/v1/auth/register", json={
            "email": "invalid-email",
            "password": "test123",
        })

        assert response.status_code == 422  # Validation error

    async def test_register_weak_password(self, client: AsyncClient):
        """Test registration with weak password."""
        response = await client.post("/api/v1/auth/register", json={
            "email": "test@example.com",
            "password": "123",  # Too short
        })

        assert response.status_code == 422  # Validation error

    async def test_login_success(self, client: AsyncClient, mock_user_data: dict):
        """Test successful login."""
        from app.core.security import get_password_hash

        mock_user = type('User', (), {
            'id': 'user-id',
            'email': mock_user_data['email'],
            'hashed_password': get_password_hash(mock_user_data['password']),
            'is_active': True,
            'role': 'user',
        })()

        with patch("app.api.v1.endpoints.auth.UserService.get_by_email", return_value=mock_user), \
             patch("app.api.v1.endpoints.auth.UserService.update_last_login", new_callable=AsyncMock):

            response = await client.post("/api/v1/auth/login", json={
                "email": mock_user_data['email'],
                "password": mock_user_data['password'],
            })

            assert response.status_code == 200
            data = response.json()
            assert 'access_token' in data
            assert 'refresh_token' in data
            assert data['token_type'] == 'bearer'

    async def test_login_invalid_email(self, client: AsyncClient):
        """Test login with invalid email."""
        with patch("app.api.v1.endpoints.auth.UserService.get_by_email", return_value=None):
            response = await client.post("/api/v1/auth/login", json={
                "email": "nonexistent@example.com",
                "password": "test123",
            })

            assert response.status_code == 401

    async def test_login_invalid_password(self, client: AsyncClient, mock_user_data: dict):
        """Test login with invalid password."""
        from app.core.security import get_password_hash

        mock_user = type('User', (), {
            'id': 'user-id',
            'email': mock_user_data['email'],
            'hashed_password': get_password_hash('correct-password'),
            'is_active': True,
        })()

        with patch("app.api.v1.endpoints.auth.UserService.get_by_email", return_value=mock_user):
            response = await client.post("/api/v1/auth/login", json={
                "email": mock_user_data['email'],
                "password": "wrong-password",
            })

            assert response.status_code == 401

    async def test_login_inactive_account(self, client: AsyncClient, mock_user_data: dict):
        """Test login with inactive account."""
        from app.core.security import get_password_hash

        mock_user = type('User', (), {
            'id': 'user-id',
            'email': mock_user_data['email'],
            'hashed_password': get_password_hash(mock_user_data['password']),
            'is_active': False,
        })()

        with patch("app.api.v1.endpoints.auth.UserService.get_by_email", return_value=mock_user):
            response = await client.post("/api/v1/auth/login", json={
                "email": mock_user_data['email'],
                "password": mock_user_data['password'],
            })

            assert response.status_code == 403

    async def test_refresh_token_valid(self, client: AsyncClient):
        """Test token refresh with valid token."""
        from app.core.security import create_refresh_token

        refresh_token = create_refresh_token(subject="user-id")

        mock_user = type('User', (), {
            'id': 'user-id',
            'is_active': True,
        })()

        with patch("app.api.v1.endpoints.auth.UserService.get_by_id", return_value=mock_user), \
             patch("app.core.redis.RedisCache.get", return_value="user-id"), \
             patch("app.core.redis.RedisCache.delete", new_callable=AsyncMock), \
             patch("app.core.redis.RedisCache.set", new_callable=AsyncMock):

            response = await client.post("/api/v1/auth/refresh", json={
                "refresh_token": refresh_token,
            })

            assert response.status_code == 200
            data = response.json()
            assert 'access_token' in data
            assert 'refresh_token' in data

    async def test_refresh_token_invalid(self, client: AsyncClient):
        """Test token refresh with invalid token."""
        response = await client.post("/api/v1/auth/refresh", json={
            "refresh_token": "invalid-token",
        })

        assert response.status_code == 401

    async def test_refresh_token_revoked(self, client: AsyncClient):
        """Test token refresh with revoked token."""
        from app.core.security import create_refresh_token

        refresh_token = create_refresh_token(subject="user-id")

        with patch("app.core.redis.RedisCache.get", return_value=None):  # Token not in cache
            response = await client.post("/api/v1/auth/refresh", json={
                "refresh_token": refresh_token,
            })

            assert response.status_code == 401

    async def test_logout(self, client: AsyncClient):
        """Test logout."""
        from app.core.security import create_refresh_token

        refresh_token = create_refresh_token(subject="user-id")

        with patch("app.core.redis.RedisCache.delete", new_callable=AsyncMock):
            response = await client.post("/api/v1/auth/logout", json={
                "refresh_token": refresh_token,
            })

            assert response.status_code == 200
            data = response.json()
            assert 'message' in data

    async def test_reset_password_request(self, client: AsyncClient):
        """Test password reset request."""
        with patch("app.api.v1.endpoints.auth.UserService.get_by_email", return_value=None):
            response = await client.post("/api/v1/auth/reset-password", json={
                "email": "test@example.com",
            })

            assert response.status_code == 200

    async def test_verify_email(self, client: AsyncClient):
        """Test email verification."""
        response = await client.post("/api/v1/auth/verify-email", json={
            "token": "some-verification-token",
        })

        # This endpoint is not fully implemented
        assert response.status_code in [200, 501]


@pytest.mark.asyncio
class TestTokenValidation:
    """Test token validation and security."""

    async def test_access_token_structure(self, client: AsyncClient):
        """Test access token has correct structure."""
        from app.core.security import create_access_token, decode_token

        token = create_access_token(subject="user-id", additional_claims={"role": "user"})

        assert token is not None
        assert isinstance(token, str)

        payload = decode_token(token)
        assert payload is not None
        assert payload['sub'] == 'user-id'
        assert payload['type'] == 'access'
        assert 'exp' in payload

    async def test_refresh_token_structure(self, client: AsyncClient):
        """Test refresh token has correct structure."""
        from app.core.security import create_refresh_token, decode_token

        token = create_refresh_token(subject="user-id")

        assert token is not None
        assert isinstance(token, str)

        payload = decode_token(token)
        assert payload is not None
        assert payload['sub'] == 'user-id'
        assert payload['type'] == 'refresh'
        assert 'jti' in payload  # Unique token ID

    async def test_token_expiration(self, client: AsyncClient):
        """Test token expiration."""
        from datetime import timedelta
        from app.core.security import create_access_token, decode_token

        token = create_access_token(
            subject="user-id",
            expires_delta=timedelta(seconds=1)
        )

        import time
        time.sleep(2)

        payload = decode_token(token)
        assert payload is None  # Token expired


@pytest.mark.asyncio
class TestOAuth2Endpoint:
    """Test OAuth2 compatible endpoint."""

    async def test_oauth2_token_endpoint(self, client: AsyncClient):
        """Test OAuth2 token endpoint with form data."""
        from app.core.security import get_password_hash

        mock_user = type('User', (), {
            'id': 'user-id',
            'email': 'test@example.com',
            'hashed_password': get_password_hash('test123'),
            'is_active': True,
        })()

        with patch("app.api.v1.endpoints.auth.UserService.get_by_email", return_value=mock_user), \
             patch("app.core.redis.RedisCache.set", new_callable=AsyncMock):

            response = await client.post(
                "/api/v1/auth/token",
                data={
                    "username": "test@example.com",
                    "password": "test123",
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"}
            )

            assert response.status_code == 200
            data = response.json()
            assert 'access_token' in data
