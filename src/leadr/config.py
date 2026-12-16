"""Application configuration management.

This module defines the configuration settings for the LEADR application using
Pydantic Settings. Configuration values are loaded from environment variables
and .env files, with validation and type checking.

Environment files:
    - .env: Production/development configuration (default)
    - .env.test: Test environment configuration (when ENV=TEST)

Example:
    Settings are automatically loaded based on the ENV variable:

    >>> from leadr.config import settings
    >>> settings.API_PREFIX
    '/v1'
"""

import os
from pathlib import Path

from pydantic import Field, HttpUrl, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from leadr.auth.services.api_key_crypto import is_superadmin_api_key

# Use current working directory so .env is loaded from where the app is run
# This allows leadr-cloud to wrap leadr-oss while using its own .env
PROJ_ROOT = Path.cwd()


class CommonSettings(BaseSettings):
    """Base configuration settings shared across all environments.

    This class defines all configuration fields that are common to both
    production and test environments. Specific environment classes can
    override defaults or add environment-specific settings.

    All settings can be configured via environment variables matching the
    field names (case-sensitive).
    """

    model_config = SettingsConfigDict(case_sensitive=True, extra="ignore")

    APP: str = Field(
        default="LEADR",
        description="Application name identifier",
    )
    ENV: str = Field(
        default=...,
        description="Environment name (e.g., 'DEV', 'PROD', 'TEST'). Required.",
    )
    DEBUG: bool = Field(
        default=False,
        description="Enable debug mode with verbose logging and error details",
    )

    # API Configuration
    API_PREFIX: str = Field(
        default="/v1",
        description="API route prefix for versioning (e.g., '/v1')",
    )

    BASE_URL: HttpUrl = Field(
        default=HttpUrl("http://localhost:8000"),
        description="Base URL for the API server (e.g., 'https://api.leadr.gg')",
    )
    DASHBOARD_URL: HttpUrl = Field(
        default=HttpUrl("http://localhost:8000"),
        description="URL for the web dashboard (e.g., 'https://dashboard.leadr.gg')",
    )
    BOARDS_UI_DOMAIN: str | None = Field(
        default=None,
        description="Base URL for public board UI (e.g., 'https://boards.leadr.gg'). "
        "When set, enables url/url_short fields in Game and Board API responses.",
    )

    # Database Configuration
    DB_HOST: str = Field(
        default="localhost",
        description="PostgreSQL database host",
    )
    DB_PORT: int = Field(
        default=5432,
        description="PostgreSQL database port",
    )
    DB_NAME: str = Field(
        default="leadr",
        description="PostgreSQL database name",
    )
    DB_USER: str = Field(
        default="leadr",
        description="PostgreSQL database user",
    )
    DB_PASSWORD: str = Field(
        default="leadr",
        description="PostgreSQL database password",
    )
    DB_HOST_DIRECT: str | None = Field(
        default=None,
        description="Direct PostgreSQL host for migrations (bypasses connection pooler). "
        "If not set, falls back to DB_HOST. For Neon, use the non-pooler endpoint.",
    )

    # Database Connection Pool Settings
    DB_POOL_SIZE: int = Field(
        default=20,
        description="Number of database connections to maintain in the pool",
    )
    DB_POOL_MAX_OVERFLOW: int = Field(
        default=10,
        description="Maximum overflow connections beyond pool size",
    )
    DB_POOL_RECYCLE: int = Field(
        default=3600,
        description="Recycle database connections after this many seconds (default: 1 hour)",
    )
    DB_ECHO: bool = Field(
        default=False,
        description="Log all SQL queries to stdout (useful for debugging)",
    )

    # JWT Configuration
    JWT_SECRET: str = Field(
        default="your-super-secret-jwt-key-change-in-production",
        description="Secret key for JWT token signing. MUST be changed in production.",
    )
    JWT_LIFETIME_SECONDS: int = Field(
        default=3600,
        description="JWT token lifetime in seconds (default: 1 hour)",
    )

    # Device Token Configuration (Phase 1: Short-lived tokens + refresh)
    ACCESS_TOKEN_EXPIRY_HOURS: int = Field(
        default=24,
        description="Device access token expiration time in hours (default: 24 hours)",
    )
    REFRESH_TOKEN_EXPIRY_DAYS: int = Field(
        default=30,
        description="Device refresh token expiration time in days (default: 30 days)",
    )

    # API Key Configuration
    API_KEY_SECRET: str = Field(
        default="your-super-secret-api-key-pepper-change-in-production",
        description="Secret pepper for API key hashing. MUST be changed in production.",
    )
    API_KEY_USAGE_UPDATE_THRESHOLD_SECONDS: int = Field(
        default=300,
        description="Only update API key last_used_at if older than this (default: 5 minutes)",
    )

    # Superadmin Bootstrap Configuration
    SUPERADMIN_ACCOUNT_NAME: str = Field(
        default="LEADR",
        description="Name of the system account for superadmin users",
    )
    SUPERADMIN_ACCOUNT_SLUG: str = Field(
        default="leadr",
        description="URL-friendly slug for the superadmin system account",
    )
    SUPERADMIN_EMAIL: str = Field(
        default="admin@leadr.gg",
        description="Email address for the superadmin user",
    )
    SUPERADMIN_DISPLAY_NAME: str = Field(
        default="LEADR Admin",
        description="Display name for the superadmin user",
    )
    SUPERADMIN_API_KEY: str = Field(
        default=...,
        description=(
            "API key for the superadmin user: 'ldr_' followed by 64-128 letters or digits, "
            "longer than standard keys because it has system-wide powers. "
            "Generate with: echo \"ldr_$(openssl rand -base64 60 | tr -d '/+=\\n')\""
        ),
    )

    @field_validator("SUPERADMIN_API_KEY")
    @classmethod
    def validate_superadmin_api_key(cls, v: str) -> str:
        if not is_superadmin_api_key(v):
            raise ValueError(
                "SUPERADMIN_API_KEY must be 'ldr_' followed by 64-128 letters or digits. "
                "Generate one with: echo \"ldr_$(openssl rand -base64 60 | tr -d '/+=\\n')\""
            )
        return v

    SUPERADMIN_API_KEY_NAME: str = Field(
        default="Superadmin Key",
        description="Display name for the superadmin API key",
    )

    # Crypto/Keys Configuration
    KEYS_PATH: Path = Field(
        default=PROJ_ROOT / ".keys",
        description="Directory path for storing cryptographic keys",
    )

    SOURCE_OAUTH_BASE_URL: HttpUrl = Field(
        default=HttpUrl("http://localhost:8000"),
        description="Base URL for OAuth provider",
    )

    ENABLE_ADMIN_API: bool = Field(
        default=False,
        description="Enable admin API endpoints",
    )
    ENABLE_CLIENT_API: bool = Field(
        default=False,
        description="Enable client API endpoints",
    )
    JOB_MODE: bool = Field(
        default=False,
        description="Set to True for standalone job scripts (backup, restore, clear_board) "
        "that don't need the API enabled.",
    )

    TESTING_EMAIL: str = Field(
        default="hello@example.com",
        description="Email address used for testing purposes",
    )

    MAILGUN_API_KEY: str = Field(
        default="mailgun_api_key",
        description="Mailgun API key for email sending",
    )
    MAILGUN_API_URL: str = Field(
        default="https://api.eu.mailgun.net",
        description="Mailgun API URL for email sending",
    )
    MAILGUN_DOMAIN: str = Field(
        default="example.mailgun.org",
        description="Mailgun domain for email sending",
    )
    FROM_EMAIL: str = Field(
        default="noreply",
        description="Local part of sender email address (before @). "
        "Combined with MAILGUN_DOMAIN to form full address (see `default_from_email`).",
    )

    @property
    def default_from_email(self) -> str:
        """Get the full default from email address ({FROM_EMAIL}@{MAILGUN_DOMAIN})."""
        return f"{self.FROM_EMAIL}@{self.MAILGUN_DOMAIN}"

    # Registration Configuration
    VERIFICATION_CODE_EXPIRY_SECONDS: int = Field(
        default=600,
        description="Expiry time for email verification codes in seconds (default: 10 minutes)",
    )
    VERIFICATION_TOKEN_EXPIRY_SECONDS: int = Field(
        default=600,
        description="Expiry time for verification JWT tokens in seconds (default: 10 minutes)",
    )
    REGISTRATION_RATE_LIMIT_PER_HOUR: int = Field(
        default=3,
        description="Maximum verification code requests per email per hour (default: 3)",
    )
    INVITE_CODE_EXPIRY_SECONDS: int = Field(
        default=86400,
        description="Expiry time for invite codes in seconds (default: 24 hours)",
    )

    # Background Task Configuration
    BACKGROUND_TASKS_ENABLED: bool = Field(
        default=True,
        description="Enable background task scheduler (board templates, expiry, nonce cleanup). "
        "Set to false to disable all background tasks (useful for read-only replicas).",
    )
    BACKGROUND_TASK_TEMPLATE_INTERVAL: int = Field(
        default=60,
        description="Interval in seconds for processing due board templates (default: 60s)",
    )
    BACKGROUND_TASK_EXPIRE_INTERVAL: int = Field(
        default=60,
        description="Interval in seconds for expiring boards (default: 60s)",
    )
    BACKGROUND_TASK_NONCE_CLEANUP_INTERVAL: int = Field(
        default=3600,
        description="Interval in seconds for cleaning up expired nonces (default: 3600s / 1 hour)",
    )
    BACKGROUND_TASK_RETRY_DELAYS: list[int] = Field(
        default=[30, 60, 120, 240, 480],
        description="Retry delays in seconds. Length = max attempts. "
        "Default: 5 retries with exponential backoff (30s, 60s, 2min, 4min, 8min).",
    )
    ADMIN_NOTIFICATION_EMAIL: str = Field(
        default="",
        description="Email address for admin notifications (e.g., task failures). "
        "Leave empty to disable admin notifications.",
    )

    # Anti-Cheat Configuration
    ANTICHEAT_ENABLED: bool = Field(
        default=False,
        description="Enable anti-cheat checks on score submissions",
    )
    # Rate Limit Tiers (submissions per hour)
    ANTICHEAT_RATE_LIMIT_TIER_A: int = Field(
        default=100,
        description="Rate limit for Tier A (trusted) devices: submissions per hour",
    )
    ANTICHEAT_RATE_LIMIT_TIER_B: int = Field(
        default=50,
        description="Rate limit for Tier B (verified) devices: submissions per hour",
    )
    ANTICHEAT_RATE_LIMIT_TIER_C: int = Field(
        default=20,
        description="Rate limit for Tier C (unverified) devices: submissions per hour",
    )
    # Outlier Detection Thresholds (standard deviations)
    ANTICHEAT_OUTLIER_THRESHOLD_TIER_A: float = Field(
        default=4.0,
        description="Outlier threshold for Tier A devices: standard deviations from mean",
    )
    ANTICHEAT_OUTLIER_THRESHOLD_TIER_B: float = Field(
        default=3.0,
        description="Outlier threshold for Tier B devices: standard deviations from mean",
    )
    ANTICHEAT_OUTLIER_THRESHOLD_TIER_C: float = Field(
        default=2.5,
        description="Outlier threshold for Tier C devices: standard deviations from mean",
    )

    # SDK Fingerprint Bug Workaround
    # First Godot SDK version with web fingerprint fix (OS.get_unique_id() returns empty on web)
    GODOT_SDK_FINGERPRINT_FIX_VERSION: str = Field(
        default="0.2.0",
        description="First Godot SDK version with web fingerprint fix. "
        "Earlier versions on web platform skip identity rate limiting.",
    )

    # Other Anti-Cheat Thresholds
    ANTICHEAT_MIN_SAMPLES_FOR_STATS: int = Field(
        default=10,
        description=(
            "Minimum number of scores required before statistical outlier detection is enabled"
        ),
    )
    ANTICHEAT_DUPLICATE_WINDOW_SECONDS: int = Field(
        default=300,
        description=(
            "Time window in seconds for detecting duplicate score submissions (default: 5 minutes)"
        ),
    )
    ANTICHEAT_VELOCITY_THRESHOLD_SECONDS: float = Field(
        default=2.0,
        description="Minimum time between submissions to avoid velocity detection (in seconds)",
    )

    # GeoIP Configuration
    MAXMIND_ACCOUNT_ID: str = Field(
        default="",
        description="MaxMind account ID for database downloads (used for basic auth)",
    )
    MAXMIND_LICENSE_KEY: str = Field(
        default="",
        description="MaxMind license key for database downloads (used for basic auth)",
    )
    MAXMIND_CITY_DB_URL: str = Field(
        default="https://download.maxmind.com/geoip/databases/GeoLite2-City/download?suffix=tar.gz",
        description="MaxMind GeoLite2 City database download URL",
    )
    MAXMIND_COUNTRY_DB_URL: str = Field(
        default="https://download.maxmind.com/geoip/databases/GeoLite2-Country/download?suffix=tar.gz",
        description="MaxMind GeoLite2 Country database download URL",
    )
    GEOIP_DATABASE_PATH: Path = Field(
        default=PROJ_ROOT / ".geoip",
        description="Directory path for storing GeoIP databases",
    )
    GEOIP_REFRESH_DAYS: int = Field(
        default=7,
        description="Number of days between GeoIP database refresh downloads (default: 7 days)",
    )
    DEV_OVERRIDE_IP: str | None = Field(
        default=None,
        description="Override IP address for development/testing (bypasses localhost detection)",
    )
    GEOIP_DOWNLOAD_ENABLED: bool = Field(
        default=True,
        description="Enable GeoIP database downloads on startup. Set to False when downloads "
        "are handled by init container.",
    )

    # Score Configuration
    SCORE_METADATA_MAX_SIZE_BYTES: int = Field(
        default=1024,
        description="Maximum size in bytes for score metadata JSON (default: 1KB)",
    )

    # Logging Configuration
    LOG_TO_FILE: bool = Field(
        default=False,
        description="Enable file logging in addition to stdout",
    )
    LOG_DIR: Path = Field(
        default=Path("/var/log/leadr"),
        description="Directory for log files when LOG_TO_FILE is enabled",
    )
    LOG_JSON: bool = Field(
        default=True,
        description="Use JSON format for logs (disable for colored console in dev)",
    )

    # CORS Configuration
    CORS_ALLOW_ORIGINS: list[str] = Field(
        default=["*"],
        description="Allowed CORS origins. Use ['*'] for all origins (required for game clients).",
    )
    CORS_ALLOW_CREDENTIALS: bool = Field(
        default=False,
        description="Allow credentials in CORS. Must be False when origins is ['*'].",
    )
    CORS_ALLOW_METHODS: list[str] = Field(
        default=["GET", "POST", "PATCH", "OPTIONS"],
        description="HTTP methods allowed for CORS requests.",
    )
    CORS_ALLOW_HEADERS: list[str] = Field(
        default=[
            "authorization",
            "content-type",
            "leadr-client-nonce",
            "leadr-client",
            "leadr-api-key",
            "user-agent",
        ],
        description="HTTP headers allowed in CORS requests.",
    )
    CORS_MAX_AGE: int = Field(
        default=600,
        description="Seconds to cache preflight responses (default: 10 minutes).",
    )

    # Rate Limiting Configuration (4xx-based adaptive blocking)
    RATELIMIT_ENABLED: bool = Field(
        default=True,
        description="Enable 4xx-based adaptive rate limiting middleware",
    )
    RATELIMIT_4XX_THRESHOLD: int = Field(
        default=10,
        description="Number of consecutive 4xx responses before blocking an IP",
    )
    RATELIMIT_INITIAL_BLOCK_SECONDS: int = Field(
        default=60,
        description="Initial block duration in seconds after threshold exceeded",
    )
    RATELIMIT_MAX_BLOCK_SECONDS: int = Field(
        default=3600,
        description="Maximum block duration in seconds (with exponential backoff)",
    )

    # Backup Configuration
    BACKUP_ENABLED: bool = Field(
        default=False,
        description="Enable scheduled database backups to object storage",
    )
    BACKUP_STORAGE_BUCKET: str = Field(
        default="",
        description="Object storage bucket name for backups",
    )
    BACKUP_STORAGE_PREFIX: str = Field(
        default="leadr-backups",
        description="Key prefix (folder) within the backup bucket",
    )
    BACKUP_STORAGE_ENDPOINT_URL: str | None = Field(
        default=None,
        description="Endpoint URL for S3-compatible object storage providers "
        "(e.g. Hetzner, Cloudflare R2, MinIO). Required for non-AWS providers.",
    )
    BACKUP_STORAGE_REGION: str = Field(
        default="",
        description="Storage region (e.g. 'fsn1', 'us-east-1')",
    )
    BACKUP_STORAGE_ACCESS_KEY_ID: str = Field(
        default="",
        description="Access key ID for object storage authentication",
    )
    BACKUP_STORAGE_SECRET_ACCESS_KEY: str = Field(
        default="",
        description="Secret access key for object storage authentication",
    )

    @model_validator(mode="after")
    def validate_api_enabled(self):
        """Ensure at least one API (Admin or Client) is enabled, unless in job mode."""
        if self.JOB_MODE:
            return self  # Skip validation for standalone jobs
        if not self.ENABLE_ADMIN_API and not self.ENABLE_CLIENT_API:
            raise ValueError("At least one of ENABLE_ADMIN_API or ENABLE_CLIENT_API must be True")
        return self


class Settings(CommonSettings):
    """Production/development environment settings.

    Inherits all settings from CommonSettings. Loads configuration from
    the .env file at the project root.

    This is the default settings class used when ENV != 'TEST'.
    """


class TestSettings(CommonSettings):
    """Test environment settings.

    Inherits all settings from CommonSettings. Loads configuration from
    the .env.test file at the project root.

    Used automatically when ENV='TEST' (set by test.sh script).
    Test-specific overrides can be added here.
    """

    SUPERADMIN_API_KEY: str = Field(
        default="ldr_testsuperadminkeyfortestingonly0testsuperadminkeyfortestingonly0",
        description="Test superadmin API key ('ldr_' followed by 64-128 letters or digits)",
    )


settings = (
    TestSettings(_env_file=Path(PROJ_ROOT, ".env.test"))  # type: ignore[reportCallIssue]
    if os.environ.get("ENV") == "TEST"
    else Settings(_env_file=Path(PROJ_ROOT, ".env"))  # type: ignore[reportCallIssue]
)
