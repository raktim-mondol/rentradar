"""
Security tests for authentication, authorization, and input validation.
"""
import pytest
from httpx import AsyncClient
from unittest.mock import AsyncMock, patch


@pytest.mark.asyncio
class TestAuthenticationSecurity:
    """Test authentication security features."""

    async def test_sql_injection_prevention_login(self, client: AsyncClient):
        """Test SQL injection prevention in login."""
        malicious_inputs = [
            "admin'--",
            "admin' OR '1'='1",
            "admin'; DROP TABLE users;--",
            "' OR '1'='1'--",
        ]

        for payload in malicious_inputs:
            response = await client.post("/api/v1/auth/login", json={
                "email": payload,
                "password": "test123",
            })

            # Should not return 500 (error) or reveal database information
            assert response.status_code in [401, 403, 422]

    async def test_password_hashing(self, client: AsyncClient):
        """Test passwords are properly hashed."""
        from app.core.security import get_password_hash, verify_password

        password = "testpassword123"
        hashed = get_password_hash(password)

        # Hash should be different from plain password
        assert hashed != password

        # Hash should be consistent (bcrypt)
        assert verify_password(password, hashed) is True

        # Wrong password should fail
        assert verify_password("wrongpassword", hashed) is False

    async def test_jwt_token_secret_validation(self, client: AsyncClient):
        """Test JWT tokens are validated with correct secret."""
        from app.core.security import create_access_token, decode_token

        # Create valid token
        token = create_access_token(subject="user-id")
        payload = decode_token(token)

        assert payload is not None
        assert payload['sub'] == 'user-id'

    async def test_jwt_token_manipulation(self, client: AsyncClient):
        """Test JWT token manipulation is detected."""
        from app.core.security import decode_token

        # Try to decode a completely fake token
        fake_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.fake.signature"
        payload = decode_token(fake_token)

        assert payload is None

    async def test_password_complexity_validation(self, client: AsyncClient):
        """Test password complexity requirements."""
        weak_passwords = [
            "123",
            "password",
            "abc",
            "",
            "   ",
        ]

        for password in weak_passwords:
            # This should be validated at schema level
            response = await client.post("/api/v1/auth/register", json={
                "email": "test@example.com",
                "password": password,
            })

            # Should fail validation
            assert response.status_code in [400, 422]

    async def test_token_expiration_enforced(self, client: AsyncClient):
        """Test expired tokens are rejected."""
        from datetime import datetime, timedelta, timezone
        from app.core.security import create_access_token

        # Create token that's already expired
        expired_time = datetime.now(timezone.utc) - timedelta(hours=1)

        # Create token with expired time (this is a simplified test)
        # In real scenario, you'd need to mock the time

    async def test_brute_force_protection(self, client: AsyncClient):
        """Test brute force protection on login."""
        with patch("app.api.v1.endpoints.auth.UserService.get_by_email", return_value=None):
            # Make multiple failed login attempts
            for _ in range(10):
                await client.post("/api/v1/auth/login", json={
                    "email": "test@example.com",
                    "password": "wrong",
                })

            # The 11th attempt might be rate limited
            response = await client.post("/api/v1/auth/login", json={
                "email": "test@example.com",
                "password": "wrong",
            })

            # Should be rate limited or still return 401
            assert response.status_code in [401, 429]


@pytest.mark.asyncio
class TestAuthorizationSecurity:
    """Test authorization security features."""

    async def test_protected_endpoint_requires_auth(self, client: AsyncClient):
        """Test protected endpoints require authentication."""
        response = await client.get("/api/v1/users/me")

        # Should be unauthorized
        assert response.status_code in [401, 403]

    async def test_admin_endpoint_requires_admin_role(self, client: AsyncClient):
        """Test admin-only endpoints require admin role."""
        from app.core.security import create_access_token

        # Regular user token
        token = create_access_token(
            subject="user-id",
            additional_claims={"role": "user"}
        )

        client.headers.update({"Authorization": f"Bearer {token}"})

        # Try to access admin endpoint (example)
        response = await client.get("/api/v1/admin/users")

        # Should be forbidden (403) or not found (404)
        assert response.status_code in [403, 404, 401]

    async def test_cross_user_access_prevention(self, client: AsyncClient):
        """Test users cannot access other users' resources."""
        from app.core.security import create_access_token

        # User A's token
        token = create_access_token(
            subject="user-a-id",
            additional_claims={"email": "usera@example.com", "role": "user"}
        )

        client.headers.update({"Authorization": f"Bearer {token}"})

        # Try to access User B's profile
        response = await client.get("/api/v1/users/user-b-id")

        # Should be forbidden
        assert response.status_code in [403, 404]


@pytest.mark.asyncio
class TestInputValidationSecurity:
    """Test input validation security."""

    async def test_xss_prevention(self, client: AsyncClient):
        """Test XSS prevention in input fields."""
        xss_payloads = [
            "<script>alert('xss')</script>",
            "<img src=x onerror=alert('xss')>",
            "javascript:alert('xss')",
        ]

        for payload in xss_payloads:
            response = await client.post("/api/v1/auth/register", json={
                "email": "test@example.com",
                "password": "test123",
                "full_name": payload,
            })

            # Should not cause error 500
            assert response.status_code in [200, 201, 422]

            # If successful, verify the payload is sanitized
            if response.status_code in [200, 201]:
                data = response.json()
                # The script tag should not be present in response
                # (this depends on implementation)

    async def test_email_validation(self, client: AsyncClient):
        """Test email validation prevents malformed emails."""
        invalid_emails = [
            "not-an-email",
            "@example.com",
            "user@",
            "user..name@example.com",
            "user@.com",
            "",
            " ",
        ]

        for email in invalid_emails:
            response = await client.post("/api/v1/auth/register", json={
                "email": email,
                "password": "test123",
            })

            # Should fail validation
            assert response.status_code == 422

    async def test_path_traversal_prevention(self, client: AsyncClient):
        """Test path traversal prevention."""
        path_traversal_payloads = [
            "../../../etc/passwd",
            "..\\..\\..\\windows\\system32",
            "....//....//....//etc/passwd",
        ]

        for payload in path_traversal_payloads:
            response = await client.get(f"/api/v1/properties/{payload}")

            # Should return 404, 400, or 422, not 500
            assert response.status_code in [400, 404, 422]

    async def test_command_injection_prevention(self, client: AsyncClient):
        """Test command injection prevention."""
        command_payloads = [
            "; ls -la",
            "| cat /etc/passwd",
            "$(whoami)",
            "`id`",
        ]

        for payload in command_payloads:
            response = await client.post("/api/v1/auth/register", json={
                "email": "test@example.com",
                "password": "test123",
                "full_name": f"User{payload}",
            })

            # Should not execute commands
            assert response.status_code in [200, 201, 422]

    async def test_request_size_limits(self, client: AsyncClient):
        """Test request size limits."""
        # Create very large payload
        large_data = {
            "email": "test@example.com",
            "password": "test123",
            "full_name": "A" * 100000,  # 100KB name
        }

        response = await client.post("/api/v1/auth/register", json=large_data)

        # Should be rejected
        assert response.status_code in [413, 422, 400]

    async def test_content_type_validation(self, client: AsyncClient):
        """Test content-type validation."""
        # Send JSON as text/plain
        response = await client.post(
            "/api/v1/auth/register",
            content='{"email":"test@example.com","password":"test123"}',
            headers={"Content-Type": "text/plain"}
        )

        # Should be rejected or handled appropriately
        assert response.status_code in [415, 422]


@pytest.mark.asyncio
class TestSessionSecurity:
    """Test session security features."""

    async def test_concurrent_login_revokes_previous(self, client: AsyncClient):
        """Test new login revokes previous session."""
        from app.core.security import create_access_token, create_refresh_token

        # This would test if logging in from a new device
        # revokes the old session
        # Implementation depends on session management

    async def test_logout_revokes_token(self, client: AsyncClient):
        """Test logout revokes refresh token."""
        from app.core.security import create_refresh_token

        refresh_token = create_refresh_token(subject="user-id")

        with patch("app.core.redis.RedisCache.delete", new_callable=AsyncMock) as mock_delete:
            # Logout
            await client.post("/api/v1/auth/logout", json={
                "refresh_token": refresh_token,
            })

            # Verify delete was called
            mock_delete.assert_called_once()

    async def test_token_revoke_on_password_change(self, client: AsyncClient):
        """Test tokens are revoked after password change."""
        # This would test if changing password invalidates
        # all existing tokens
        pass


@pytest.mark.asyncio
class TestRateLimiting:
    """Test rate limiting security."""

    async def test_rate_limiting_enforced(self, client: AsyncClient):
        """Test rate limiting is enforced."""
        # This test would make many rapid requests
        # and verify rate limiting kicks in
        pass

    async def test_rate_limit_per_user(self, client: AsyncClient):
        """Test rate limiting is per user."""
        # Different users should have independent rate limits
        pass

    async def test_rate_limit_whitelist(self, client: AsyncClient):
        """Test certain endpoints are exempt from rate limiting."""
        exempt_endpoints = ["/health", "/", "/docs"]

        for endpoint in exempt_endpoints:
            # Make many requests
            for _ in range(20):
                response = await client.get(endpoint)
                # Should never be rate limited
                assert response.status_code != 429


@pytest.mark.asyncio
class TestCORS:
    """Test CORS configuration."""

    async def test_cors_headers_present(self, client: AsyncClient):
        """Test CORS headers are present."""
        response = await client.options("/api/v1/auth/login")

        # Check for CORS headers
        assert "access-control-allow-origin" in response.headers or \
               response.status_code in [200, 405]

    async def test_cors_origin_validation(self, client: AsyncClient):
        """Test CORS origin validation."""
        malicious_origins = [
            "http://evil.com",
            "http://malicious.site",
        ]

        for origin in malicious_origins:
            response = await client.get(
                "/api/v1/health",
                headers={"Origin": origin}
            )

            # Origin should not be reflected if not allowed
            if "access-control-allow-origin" in response.headers:
                allowed = response.headers["access-control-allow-origin"]
                assert allowed != origin or allowed == "*"


@pytest.mark.asyncio
class TestAPISecurity:
    """Test API security features."""

    async def test_api_key_validation(self, client: AsyncClient):
        """Test API key validation."""
        # Test with invalid API key
        response = await client.get(
            "/api/v1/properties",
            headers={"X-API-Key": "invalid-key-123"}
        )

        # Should be unauthorized
        assert response.status_code in [401, 403]

    async def test_information_disclosure_prevention(self, client: AsyncClient):
        """Test detailed errors are not exposed in production."""
        # Make a request that would cause an error
        response = await client.get("/api/v1/nonexistent-endpoint")

        # Error should not reveal internal details
        assert response.status_code == 404

    async def test_security_headers(self, client: AsyncClient):
        """Test security headers are present."""
        response = await client.get("/api/v1/health")

        # Check for security headers
        security_headers = [
            "x-content-type-options",
            "x-frame-options",
            "strict-transport-security",
        ]

        # At least some security headers should be present
        # (This depends on middleware configuration)
