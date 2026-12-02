"""API Key domain model."""

from datetime import UTC, datetime
from enum import Enum, StrEnum

from pydantic import Field, field_validator

from leadr.common.domain.exceptions import DomainError
from leadr.common.domain.ids import AccountID, APIKeyID, UserID
from leadr.common.domain.models import Entity


class APIKeyStatus(Enum):
    """API Key status enumeration."""

    ACTIVE = "active"
    REVOKED = "revoked"


class APIKeyRejectReason(StrEnum):
    """Why an API key failed authentication.

    Recorded in access logs for forensics. Never returned to the client, which
    only sees a generic 401 (or 403 for suspension).
    """

    NO_API_KEY = "NO_API_KEY"
    KEY_TOO_SHORT = "KEY_TOO_SHORT"
    PREFIX_NOT_FOUND = "PREFIX_NOT_FOUND"
    HASH_MISMATCH = "HASH_MISMATCH"
    KEY_REVOKED = "KEY_REVOKED"
    KEY_EXPIRED = "KEY_EXPIRED"
    USER_SUSPENDED = "USER_SUSPENDED"
    ACCOUNT_SUSPENDED = "ACCOUNT_SUSPENDED"


class APIKeyAuthenticationError(DomainError):
    """Raised when an API key cannot be used to authenticate.

    Args:
        reason: The specific reason the key was rejected.
    """

    def __init__(self, reason: APIKeyRejectReason) -> None:
        self.reason = reason
        super().__init__(f"API key rejected: {reason}")


class APIKey(Entity):
    """API Key domain entity.

    Represents an API key used to authenticate requests to the admin API.
    Each account can have multiple API keys for different purposes.
    Keys are stored hashed for security and shown only once at creation.
    Each API key is owned by a specific user within the account.
    """

    id: APIKeyID = Field(
        frozen=True,
        default_factory=APIKeyID,
        description="Unique API key identifier",
    )
    account_id: AccountID
    user_id: UserID
    name: str
    key_hash: str
    key_prefix: str
    status: APIKeyStatus = APIKeyStatus.ACTIVE
    last_used_at: datetime | None = None
    expires_at: datetime | None = None

    @field_validator("key_prefix")
    @classmethod
    def validate_key_prefix(cls, value: str) -> str:
        """Validate that key_prefix starts with 'ldr_'."""
        if not value.startswith("ldr_"):
            raise ValueError("API key prefix must start with 'ldr_'")
        return value

    def revoke(self) -> None:
        """Revoke the API key, preventing further use."""
        self.status = APIKeyStatus.REVOKED

    def is_expired(self) -> bool:
        """Check if the API key has expired.

        Returns:
            True if the key has an expiration date and it's in the past.
        """
        if self.expires_at is None:
            return False
        return datetime.now(UTC) > self.expires_at

    def is_valid(self) -> bool:
        """Check if the API key is valid for use.

        A key is valid if it's active and not expired.

        Returns:
            True if the key can be used for authentication.
        """
        return self.invalid_reason() is None

    def invalid_reason(self) -> APIKeyRejectReason | None:
        """Explain why the key cannot be used, if it cannot.

        Returns:
            KEY_REVOKED or KEY_EXPIRED when unusable (revocation wins), else None.
        """
        if self.status != APIKeyStatus.ACTIVE:
            return APIKeyRejectReason.KEY_REVOKED
        if self.is_expired():
            return APIKeyRejectReason.KEY_EXPIRED
        return None

    def record_usage(self, used_at: datetime) -> None:
        """Record that the API key was used.

        Args:
            used_at: Timestamp when the key was used.
        """
        self.last_used_at = used_at
