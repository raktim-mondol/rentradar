"""
API endpoint tests.
"""
from typing import Any

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
class TestHealthEndpoints:
    """Test health check endpoints."""

    async def test_health_check(self, client: AsyncClient) -> None:
        """Test health check endpoint."""
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data


@pytest.mark.asyncio
class TestAuthEndpoints:
    """Test authentication endpoints."""

    async def test_register_user(self, client: AsyncClient, mock_user_data: dict) -> None:
        """Test user registration."""
        response = await client.post("/api/v1/auth/register", json=mock_user_data)
        assert response.status_code in (201, 400)  # 201 if new, 400 if exists
        data = response.json()
        if response.status_code == 201:
            assert "email" in data
            assert data["email"] == mock_user_data["email"]

    async def test_login(self, client: AsyncClient, mock_user_data: dict) -> None:
        """Test user login."""
        # First register
        await client.post("/api/v1/auth/register", json=mock_user_data)

        # Then login
        response = await client.post(
            "/api/v1/auth/login",
            data={
                "username": mock_user_data["email"],
                "password": mock_user_data["password"],
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data

    async def test_login_invalid_credentials(self, client: AsyncClient) -> None:
        """Test login with invalid credentials."""
        response = await client.post(
            "/api/v1/auth/login",
            data={
                "username": "nonexistent@example.com",
                "password": "wrongpassword",
            },
        )
        assert response.status_code == 401


@pytest.mark.asyncio
class TestUserEndpoints:
    """Test user management endpoints."""

    async def test_get_current_user(
        self,
        client: AsyncClient,
        mock_user_data: dict,
    ) -> None:
        """Test getting current user profile."""
        # Register and login
        await client.post("/api/v1/auth/register", json=mock_user_data)

        login_response = await client.post(
            "/api/v1/auth/login",
            data={
                "username": mock_user_data["email"],
                "password": mock_user_data["password"],
            },
        )
        token = login_response.json()["access_token"]

        # Get profile
        response = await client.get(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == mock_user_data["email"]

    async def test_get_current_user_unauthorized(self, client: AsyncClient) -> None:
        """Test getting profile without authentication."""
        response = await client.get("/api/v1/users/me")
        assert response.status_code == 401


@pytest.mark.asyncio
class TestPropertyEndpoints:
    """Test property endpoints."""

    async def test_create_property(
        self,
        client: AsyncClient,
        mock_user_data: dict,
        mock_property_data: dict,
    ) -> None:
        """Test creating a property."""
        # Register and login
        await client.post("/api/v1/auth/register", json=mock_user_data)
        login_response = await client.post(
            "/api/v1/auth/login",
            data={
                "username": mock_user_data["email"],
                "password": mock_user_data["password"],
            },
        )
        token = login_response.json()["access_token"]

        # Create property
        response = await client.post(
            "/api/v1/properties",
            json=mock_property_data,
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["address_line1"] == mock_property_data["address_line1"]

    async def test_list_properties(
        self,
        client: AsyncClient,
        mock_user_data: dict,
    ) -> None:
        """Test listing properties."""
        # Register and login
        await client.post("/api/v1/auth/register", json=mock_user_data)
        login_response = await client.post(
            "/api/v1/auth/login",
            data={
                "username": mock_user_data["email"],
                "password": mock_user_data["password"],
            },
        )
        token = login_response.json()["access_token"]

        # List properties
        response = await client.get(
            "/api/v1/properties",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
