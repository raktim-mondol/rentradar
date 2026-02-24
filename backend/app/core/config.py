"""
Application configuration and settings.
"""
from functools import lru_cache
from typing import Literal, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with environment variable support."""

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "RentRadar API"
    app_version: str = "1.0.0"
    api_version: str = "v1"
    environment: Literal["development", "staging", "production"] = "development"
    log_level: str = "INFO"
    debug: bool = False

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Database
    database_url: str = Field(
        default="postgresql://rentradar:password@localhost:5432/rentradar"
    )
    postgres_user: str = "rentradar"
    postgres_password: str = "password"
    postgres_db: str = "rentradar"
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    # Redis
    redis_url: str = "redis://localhost:6379"
    redis_cache_ttl: int = 86400  # 24 hours
    redis_alert_ttl: int = 604800  # 7 days

    # Supabase
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""

    # JWT
    jwt_secret: str = Field(default="change-this-secret-in-production")
    jwt_algorithm: str = "RS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 7

    # CORS
    cors_origins: str = "http://localhost:3000,https://app.rentradar.com.au"

    # Rate Limiting
    rate_limit_requests: int = 100
    rate_limit_period: int = 60

    # Stripe
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_publishable_key: str = ""
    stripe_price_id_free: str = ""
    stripe_price_id_premium: str = ""
    stripe_price_id_agency: str = ""

    # AI Services
    openai_api_key: str = ""
    anthropic_api_key: str = ""

    # Email
    sendgrid_api_key: str = ""
    sendgrid_from_email: str = "noreply@rentradar.com.au"

    # Property APIs
    domain_api_key: str = ""
    domain_api_url: str = "https://api.domain.com.au"
    proptrack_api_key: str = ""
    corelogic_api_key: str = ""
    abs_api_key: str = ""

    # Feature Flags
    enable_mock_data: bool = True
    enable_alerts: bool = True
    enable_exports: bool = True

    # Alert System
    alert_check_interval: int = 300  # 5 minutes

    # AWS
    aws_s3_bucket: str = ""
    aws_s3_region: str = "ap-southeast-2"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""

    # Twilio
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_phone_number: str = ""

    # Firebase
    firebase_project_id: str = ""
    firebase_private_key: str = ""

    # Sentry
    sentry_dsn: str = ""

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse CORS origins from comma-separated string."""
        return [origin.strip() for origin in self.cors_origins.split(",")]

    @property
    def sync_database_url(self) -> str:
        """Get synchronous database URL for Alembic."""
        return self.database_url.replace("+asyncpg", "")


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Global settings instance
settings = get_settings()
