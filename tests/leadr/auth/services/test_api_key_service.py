"""Tests for APIKey service."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from leadr.accounts.domain.account import AccountStatus
from leadr.accounts.domain.user import User, UserStatus
from leadr.auth.domain.api_key import (
    APIKey,
    APIKeyAuthenticationError,
    APIKeyRejectReason,
    APIKeyStatus,
)
from leadr.auth.services.api_key_crypto import hash_api_key
from leadr.auth.services.api_key_service import APIKeyService
from leadr.common.domain.exceptions import EntityNotFoundError
from leadr.common.domain.ids import AccountID, APIKeyID, UserID
from leadr.common.domain.pagination_result import PaginatedResult
from leadr.config import settings

VALID_PLAIN_KEY = "ldr_valid_key_for_testing"


def _make_key_and_user(
    key_hash: str | None = None,
    status: APIKeyStatus = APIKeyStatus.ACTIVE,
    expires_at: datetime | None = None,
    user_status: UserStatus = UserStatus.ACTIVE,
) -> tuple[APIKey, User]:
    """Build a matching APIKey and User pair for validation tests."""
    account_id = AccountID(uuid4())
    user_id = UserID(uuid4())
    api_key = APIKey(
        account_id=account_id,
        user_id=user_id,
        name="Test Key",
        key_hash=key_hash or hash_api_key(VALID_PLAIN_KEY, settings.API_KEY_SECRET),
        key_prefix=VALID_PLAIN_KEY[:14],
        status=status,
        expires_at=expires_at,
    )
    user = User(
        id=user_id,
        account_id=account_id,
        email="test@example.com",
        display_name="Test User",
        status=user_status,
    )
    return api_key, user


@pytest.fixture
def mock_session():
    """Mock database session."""
    return MagicMock()


@pytest.fixture
def service(mock_session):
    """API key service with mocked repository."""
    return APIKeyService(mock_session, repository=MagicMock())


@pytest.mark.asyncio
class TestAPIKeyService:
    """Test suite for APIKey service."""

    async def test_create_api_key(self, service):
        """Test creating an API key with automatic generation and hashing."""
        account_id = AccountID(uuid4())
        user_id = UserID(uuid4())

        # Mock repository.create to return the entity as-is
        service.repository.create = AsyncMock(side_effect=lambda e: e)

        # Create API key via service
        api_key, plain_key = await service.create_api_key(
            account_id=account_id,
            user_id=user_id,
            name="Production Key",
            expires_at=None,
        )

        # Verify key was created
        assert api_key.account_id == account_id
        assert api_key.user_id == user_id
        assert api_key.name == "Production Key"
        assert api_key.status == APIKeyStatus.ACTIVE
        assert api_key.key_hash != ""
        assert api_key.key_prefix.startswith("ldr_")
        assert len(api_key.key_prefix) > 10  # Should have enough entropy

        # Verify plain key was returned
        assert plain_key.startswith("ldr_")
        assert len(plain_key) > 36
        assert plain_key != api_key.key_hash  # Should not be the same

        # Verify prefix matches the start of plain key
        assert plain_key.startswith(api_key.key_prefix)

        # Verify repository.create was called
        service.repository.create.assert_called_once()

    async def test_create_api_key_with_expiration(self, service):
        """Test creating an API key with an expiration date."""
        account_id = AccountID(uuid4())
        user_id = UserID(uuid4())
        now = datetime.now(UTC)
        expires_at = now + timedelta(days=90)

        # Mock repository.create to return the entity as-is
        service.repository.create = AsyncMock(side_effect=lambda e: e)

        # Create API key with expiration
        api_key, _ = await service.create_api_key(
            account_id=account_id,
            user_id=user_id,
            name="Temporary Key",
            expires_at=expires_at,
        )

        assert api_key.expires_at == expires_at
        assert api_key.is_expired() is False

    async def test_validate_api_key_success(self, service):
        """Test validating a correct API key."""
        account_id = AccountID(uuid4())
        user_id = UserID(uuid4())

        # Mock repository.create to return the entity as-is
        service.repository.create = AsyncMock(side_effect=lambda e: e)

        # Create API key to get a real plain_key and hash
        api_key, plain_key = await service.create_api_key(
            account_id=account_id,
            user_id=user_id,
            name="Test Key",
        )

        # Mock repository methods for validation
        service.repository.get_by_prefix = AsyncMock(return_value=api_key)

        # Validate the key
        validated_key = await service.validate_api_key(plain_key)

        assert validated_key is not None
        assert validated_key.id == api_key.id
        assert validated_key.account_id == account_id

        # Verify repository.get_by_prefix was called
        # Note: validate_api_key no longer updates last_used_at synchronously
        # The caller is responsible for scheduling background updates
        service.repository.get_by_prefix.assert_called_once_with(plain_key[:14])

    async def test_validate_api_key_invalid_key(self, service):
        """Test validating an invalid API key."""
        # Mock repository.get_by_prefix to return None (key not found)
        service.repository.get_by_prefix = AsyncMock(return_value=None)

        # Try to validate a non-existent key
        validated_key = await service.validate_api_key("ldr_invalid_key_12345678901234567890")

        assert validated_key is None
        service.repository.get_by_prefix.assert_called_once()

    async def test_validate_api_key_wrong_hash(self, service):
        """Test validating with wrong key value."""
        account_id = AccountID(uuid4())
        user_id = UserID(uuid4())

        # Mock repository.create to return the entity as-is
        service.repository.create = AsyncMock(side_effect=lambda e: e)

        # Create API key to get a real api_key entity
        api_key, plain_key = await service.create_api_key(
            account_id=account_id,
            user_id=user_id,
            name="Test Key",
        )

        # Try to validate with modified key (keep prefix, change rest)
        wrong_key = api_key.key_prefix + "wrong_suffix_12345678901234567890"

        # Mock repository to return the api_key when prefix is looked up
        service.repository.get_by_prefix = AsyncMock(return_value=api_key)

        validated_key = await service.validate_api_key(wrong_key)

        # Should fail because hash doesn't match
        assert validated_key is None

    async def test_validate_revoked_api_key(self, service):
        """Test that revoked keys fail validation."""
        account_id = AccountID(uuid4())
        user_id = UserID(uuid4())

        # Mock repository.create to return the entity as-is
        service.repository.create = AsyncMock(side_effect=lambda e: e)

        # Create API key
        api_key, plain_key = await service.create_api_key(
            account_id=account_id,
            user_id=user_id,
            name="Test Key",
        )

        # Revoke the key
        api_key.revoke()

        # Mock repository methods
        service.repository.get_by_prefix = AsyncMock(return_value=api_key)

        # Try to validate
        validated_key = await service.validate_api_key(plain_key)

        assert validated_key is None

    async def test_validate_expired_api_key(self, service):
        """Test that expired keys fail validation."""
        account_id = AccountID(uuid4())
        user_id = UserID(uuid4())
        now = datetime.now(UTC)
        past_date = now - timedelta(days=1)

        # Mock repository.create to return the entity as-is
        service.repository.create = AsyncMock(side_effect=lambda e: e)

        # Create API key with past expiration
        api_key, plain_key = await service.create_api_key(
            account_id=account_id,
            user_id=user_id,
            name="Expired Key",
            expires_at=past_date,
        )

        # Mock repository methods
        service.repository.get_by_prefix = AsyncMock(return_value=api_key)

        # Try to validate
        validated_key = await service.validate_api_key(plain_key)

        assert validated_key is None

    async def test_get_api_key_by_id(self, service):
        """Test retrieving an API key by ID."""
        account_id = AccountID(uuid4())
        user_id = UserID(uuid4())

        # Mock repository.create to return the entity as-is
        service.repository.create = AsyncMock(side_effect=lambda e: e)

        # Create API key
        api_key, _ = await service.create_api_key(
            account_id=account_id,
            user_id=user_id,
            name="Test Key",
        )

        # Mock repository.get_by_id to return the api_key
        service.repository.get_by_id = AsyncMock(return_value=api_key)

        # Retrieve it
        retrieved = await service.get_api_key(api_key.id)

        assert retrieved is not None
        assert retrieved.id == api_key.id
        assert retrieved.name == "Test Key"

        service.repository.get_by_id.assert_called_once_with(api_key.id)

    async def test_get_api_key_not_found(self, service):
        """Test retrieving a non-existent API key."""
        non_existent_id = APIKeyID(uuid4())

        # Mock repository.get_by_id to return None
        service.repository.get_by_id = AsyncMock(return_value=None)

        result = await service.get_api_key(non_existent_id)

        assert result is None
        service.repository.get_by_id.assert_called_once_with(non_existent_id)

    async def test_list_account_api_keys(self, service):
        """Test listing all API keys for an account."""
        account_id = AccountID(uuid4())
        user_id = UserID(uuid4())

        # Mock repository.create to return entities as-is
        service.repository.create = AsyncMock(side_effect=lambda e: e)

        # Create multiple API keys
        key1, _ = await service.create_api_key(account_id, user_id, "Production Key")
        key2, _ = await service.create_api_key(account_id, user_id, "Development Key")

        # Mock repository.filter to return both keys
        mock_result = PaginatedResult(
            items=[key1, key2],
            has_next=False,
            has_prev=False,
            next_position=None,
            prev_position=None,
        )
        service.repository.filter = AsyncMock(return_value=mock_result)

        # List them
        keys = await service.list_account_api_keys(account_id)

        assert len(keys) == 2
        names = {key.name for key in keys}
        assert "Production Key" in names
        assert "Development Key" in names

    async def test_list_account_api_keys_active_only(self, service):
        """Test listing only active API keys for an account."""
        account_id = AccountID(uuid4())
        user_id = UserID(uuid4())

        # Mock repository.create to return entities as-is
        service.repository.create = AsyncMock(side_effect=lambda e: e)

        # Create API keys
        active_key, _ = await service.create_api_key(account_id, user_id, "Active Key")
        revoked_key, _ = await service.create_api_key(account_id, user_id, "Revoked Key")
        revoked_key.revoke()

        # Mock repository.filter to return only active key when active_only=True
        mock_result = PaginatedResult(
            items=[active_key],
            has_next=False,
            has_prev=False,
            next_position=None,
            prev_position=None,
        )
        service.repository.filter = AsyncMock(return_value=mock_result)

        # List active only
        active_keys = await service.list_account_api_keys(account_id, active_only=True)

        assert len(active_keys) == 1
        assert active_keys[0].name == "Active Key"

        # Verify filter was called with active_only=True
        service.repository.filter.assert_called_once()
        call_kwargs = service.repository.filter.call_args.kwargs
        assert call_kwargs["active_only"] is True

    async def test_count_active_api_keys(self, service):
        """Test counting active API keys for an account."""
        account_id = AccountID(uuid4())

        # Mock repository.count_active_by_account to return 2
        service.repository.count_active_by_account = AsyncMock(return_value=2)

        # Count active
        count = await service.count_active_api_keys(account_id)

        assert count == 2
        service.repository.count_active_by_account.assert_called_once_with(account_id)

    async def test_revoke_api_key(self, service):
        """Test revoking an API key."""
        account_id = AccountID(uuid4())
        user_id = UserID(uuid4())

        # Mock repository.create to return the entity as-is
        service.repository.create = AsyncMock(side_effect=lambda e: e)

        # Create API key
        api_key, _ = await service.create_api_key(account_id, user_id, "Test Key")

        assert api_key.status == APIKeyStatus.ACTIVE

        # Mock repository methods for revoke
        service.repository.get_by_id = AsyncMock(return_value=api_key)
        service.repository.update = AsyncMock(side_effect=lambda e: e)

        # Revoke it
        revoked = await service.revoke_api_key(api_key.id)

        assert revoked.status == APIKeyStatus.REVOKED

        # Verify repository methods were called
        service.repository.get_by_id.assert_called_once_with(api_key.id)
        service.repository.update.assert_called_once()

    async def test_record_api_key_usage(self, service):
        """Test recording API key usage."""
        account_id = AccountID(uuid4())
        user_id = UserID(uuid4())

        # Mock repository.create to return the entity as-is
        service.repository.create = AsyncMock(side_effect=lambda e: e)

        # Create API key
        api_key, _ = await service.create_api_key(account_id, user_id, "Test Key")

        assert api_key.last_used_at is None

        # Mock repository methods for record_usage
        service.repository.get_by_id = AsyncMock(return_value=api_key)
        service.repository.update = AsyncMock(side_effect=lambda e: e)

        # Record usage
        usage_time = datetime.now(UTC)
        updated = await service.record_usage(api_key.id, usage_time)

        assert updated.last_used_at == usage_time

        # Verify repository methods were called
        service.repository.get_by_id.assert_called_once_with(api_key.id)
        service.repository.update.assert_called_once()

    async def test_validate_api_key_does_not_update_last_used_at(self, service):
        """Test that validate_api_key does not update last_used_at synchronously.

        The caller is responsible for checking should_update_usage() and scheduling
        a background task via record_usage_async() if needed.
        """
        account_id = AccountID(uuid4())
        user_id = UserID(uuid4())

        # Mock repository.create to return the entity as-is
        service.repository.create = AsyncMock(side_effect=lambda e: e)

        # Create API key
        api_key, plain_key = await service.create_api_key(account_id, user_id, "Test Key")

        assert api_key.last_used_at is None

        # Mock repository methods for validation
        service.repository.get_by_prefix = AsyncMock(return_value=api_key)
        service.repository.update = AsyncMock()

        # Validate the key (should NOT record usage synchronously)
        validated_key = await service.validate_api_key(plain_key)

        assert validated_key is not None
        # last_used_at should still be None since we don't update synchronously
        assert validated_key.last_used_at is None

        # Verify get_by_prefix was called but update was NOT called
        service.repository.get_by_prefix.assert_called_once()
        service.repository.update.assert_not_called()

    async def test_revoke_api_key_not_found(self, service):
        """Test that revoking a non-existent API key raises EntityNotFoundError."""
        non_existent_id = APIKeyID(uuid4())

        # Mock repository.get_by_id to return None
        service.repository.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(EntityNotFoundError) as exc_info:
            await service.revoke_api_key(non_existent_id)

        assert "APIKey not found" in str(exc_info.value)
        service.repository.get_by_id.assert_called_once_with(non_existent_id)

    async def test_update_api_key_status_not_found(self, service):
        """Test that updating status of non-existent API key raises EntityNotFoundError."""
        non_existent_id = APIKeyID(uuid4())

        # Mock repository.get_by_id to return None
        service.repository.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(EntityNotFoundError) as exc_info:
            await service.update_api_key_status(non_existent_id, "active")

        assert "APIKey not found" in str(exc_info.value)
        service.repository.get_by_id.assert_called_once_with(non_existent_id)

    async def test_record_usage_not_found(self, service):
        """Test that recording usage for non-existent API key raises EntityNotFoundError."""
        non_existent_id = APIKeyID(uuid4())
        now = datetime.now(UTC)

        # Mock repository.get_by_id to return None
        service.repository.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(EntityNotFoundError) as exc_info:
            await service.record_usage(non_existent_id, now)

        assert "APIKey not found" in str(exc_info.value)
        service.repository.get_by_id.assert_called_once_with(non_existent_id)

    async def test_record_usage_async_updates_last_used_at(self, service):
        """Test that record_usage_async updates last_used_at for existing key."""
        account_id = AccountID(uuid4())
        user_id = UserID(uuid4())

        api_key = APIKey(
            account_id=account_id,
            user_id=user_id,
            name="Test Key",
            key_hash="hash",
            key_prefix="ldr_test12345",
            last_used_at=None,
        )

        # Mock repository methods
        service.repository.get_by_id = AsyncMock(return_value=api_key)
        service.repository.update = AsyncMock(side_effect=lambda e: e)

        # Call record_usage_async
        await service.record_usage_async(api_key.id)

        # Verify last_used_at was updated
        service.repository.get_by_id.assert_called_once_with(api_key.id)
        service.repository.update.assert_called_once()

        # Get the updated api_key passed to update
        updated_key = service.repository.update.call_args[0][0]
        assert updated_key.last_used_at is not None
        time_diff = datetime.now(UTC) - updated_key.last_used_at
        assert time_diff.total_seconds() < 5

    async def test_record_usage_async_silently_ignores_missing_key(self, service):
        """Test that record_usage_async does not raise error for non-existent key."""
        non_existent_id = APIKeyID(uuid4())

        # Mock repository.get_by_id to return None
        service.repository.get_by_id = AsyncMock(return_value=None)
        service.repository.update = AsyncMock()

        # Should not raise - background tasks should fail silently
        await service.record_usage_async(non_existent_id)

        service.repository.get_by_id.assert_called_once_with(non_existent_id)
        service.repository.update.assert_not_called()

    async def test_validate_api_key_with_user_returns_both_entities(self, service):
        """Test that validate_api_key_with_user returns both APIKey and User."""
        api_key, user = _make_key_and_user()
        service.repository.get_by_prefix_with_user = AsyncMock(
            return_value=(api_key, user, AccountStatus.ACTIVE)
        )

        returned_key, returned_user = await service.validate_api_key_with_user(VALID_PLAIN_KEY)

        assert returned_key.id == api_key.id
        assert returned_user.id == user.id
        assert returned_user.email == "test@example.com"

    async def test_validate_api_key_with_user_rejects_unknown_prefix(self, service):
        """Test that an unknown prefix raises PREFIX_NOT_FOUND."""
        service.repository.get_by_prefix_with_user = AsyncMock(return_value=None)

        with pytest.raises(APIKeyAuthenticationError) as exc_info:
            await service.validate_api_key_with_user("ldr_invalid_key")

        assert exc_info.value.reason == APIKeyRejectReason.PREFIX_NOT_FOUND

    async def test_validate_api_key_with_user_rejects_short_key(self, service):
        """Test that a key shorter than the lookup prefix raises KEY_TOO_SHORT."""
        with pytest.raises(APIKeyAuthenticationError) as exc_info:
            await service.validate_api_key_with_user("ldr_short")

        assert exc_info.value.reason == APIKeyRejectReason.KEY_TOO_SHORT

    async def test_validate_api_key_with_user_rejects_wrong_hash(self, service):
        """Test that a hash mismatch raises HASH_MISMATCH."""
        api_key, user = _make_key_and_user(
            key_hash=hash_api_key("different_key", settings.API_KEY_SECRET)
        )
        service.repository.get_by_prefix_with_user = AsyncMock(
            return_value=(api_key, user, AccountStatus.ACTIVE)
        )

        with pytest.raises(APIKeyAuthenticationError) as exc_info:
            await service.validate_api_key_with_user(VALID_PLAIN_KEY)

        assert exc_info.value.reason == APIKeyRejectReason.HASH_MISMATCH

    async def test_validate_api_key_with_user_rejects_revoked_key(self, service):
        """Test that a revoked key raises KEY_REVOKED."""
        api_key, user = _make_key_and_user(status=APIKeyStatus.REVOKED)
        service.repository.get_by_prefix_with_user = AsyncMock(
            return_value=(api_key, user, AccountStatus.ACTIVE)
        )

        with pytest.raises(APIKeyAuthenticationError) as exc_info:
            await service.validate_api_key_with_user(VALID_PLAIN_KEY)

        assert exc_info.value.reason == APIKeyRejectReason.KEY_REVOKED

    async def test_validate_api_key_with_user_rejects_expired_key(self, service):
        """Test that an expired key raises KEY_EXPIRED."""
        api_key, user = _make_key_and_user(expires_at=datetime.now(UTC) - timedelta(days=1))
        service.repository.get_by_prefix_with_user = AsyncMock(
            return_value=(api_key, user, AccountStatus.ACTIVE)
        )

        with pytest.raises(APIKeyAuthenticationError) as exc_info:
            await service.validate_api_key_with_user(VALID_PLAIN_KEY)

        assert exc_info.value.reason == APIKeyRejectReason.KEY_EXPIRED

    async def test_validate_api_key_with_user_rejects_suspended_user(self, service):
        """Test that a valid key belonging to a suspended user raises USER_SUSPENDED."""
        api_key, user = _make_key_and_user(user_status=UserStatus.SUSPENDED)
        service.repository.get_by_prefix_with_user = AsyncMock(
            return_value=(api_key, user, AccountStatus.ACTIVE)
        )

        with pytest.raises(APIKeyAuthenticationError) as exc_info:
            await service.validate_api_key_with_user(VALID_PLAIN_KEY)

        assert exc_info.value.reason == APIKeyRejectReason.USER_SUSPENDED

    async def test_validate_api_key_with_user_rejects_suspended_account(self, service):
        """Test that a valid key on a suspended account raises ACCOUNT_SUSPENDED."""
        api_key, user = _make_key_and_user()
        service.repository.get_by_prefix_with_user = AsyncMock(
            return_value=(api_key, user, AccountStatus.SUSPENDED)
        )

        with pytest.raises(APIKeyAuthenticationError) as exc_info:
            await service.validate_api_key_with_user(VALID_PLAIN_KEY)

        assert exc_info.value.reason == APIKeyRejectReason.ACCOUNT_SUSPENDED

    async def test_validate_api_key_with_user_allows_invited_user(self, service):
        """Test that invited users are not blocked by the status check."""
        api_key, user = _make_key_and_user(user_status=UserStatus.INVITED)
        service.repository.get_by_prefix_with_user = AsyncMock(
            return_value=(api_key, user, AccountStatus.ACTIVE)
        )

        _, returned_user = await service.validate_api_key_with_user(VALID_PLAIN_KEY)

        assert returned_user.status == UserStatus.INVITED

    async def test_validate_api_key_with_user_checks_hash_before_status(self, service):
        """Test that a wrong key for a suspended account reports HASH_MISMATCH.

        Suspension must only be revealed to callers holding the genuine key.
        """
        api_key, user = _make_key_and_user(
            key_hash=hash_api_key("different_key", settings.API_KEY_SECRET),
            user_status=UserStatus.SUSPENDED,
        )
        service.repository.get_by_prefix_with_user = AsyncMock(
            return_value=(api_key, user, AccountStatus.SUSPENDED)
        )

        with pytest.raises(APIKeyAuthenticationError) as exc_info:
            await service.validate_api_key_with_user(VALID_PLAIN_KEY)

        assert exc_info.value.reason == APIKeyRejectReason.HASH_MISMATCH


class TestAPIKeyServiceShouldUpdateUsage:
    """Test suite for synchronous should_update_usage method."""

    def test_should_update_usage_returns_true_when_last_used_is_none(self, service):
        """Test that should_update_usage returns True when last_used_at is None."""
        account_id = AccountID(uuid4())
        user_id = UserID(uuid4())

        api_key = APIKey(
            account_id=account_id,
            user_id=user_id,
            name="Test Key",
            key_hash="hash",
            key_prefix="ldr_test12345",
            last_used_at=None,
        )

        assert service.should_update_usage(api_key) is True

    def test_should_update_usage_returns_true_when_last_used_is_stale(self, service):
        """Test that should_update_usage returns True when last_used_at is older than threshold."""
        account_id = AccountID(uuid4())
        user_id = UserID(uuid4())

        # Set last_used_at to 10 minutes ago (threshold is 5 minutes by default)
        stale_time = datetime.now(UTC) - timedelta(minutes=10)

        api_key = APIKey(
            account_id=account_id,
            user_id=user_id,
            name="Test Key",
            key_hash="hash",
            key_prefix="ldr_test12345",
            last_used_at=stale_time,
        )

        assert service.should_update_usage(api_key) is True

    def test_should_update_usage_returns_false_when_last_used_is_recent(self, service):
        """Test that should_update_usage returns False when last_used_at is recent."""
        account_id = AccountID(uuid4())
        user_id = UserID(uuid4())

        # Set last_used_at to 1 minute ago (threshold is 5 minutes by default)
        recent_time = datetime.now(UTC) - timedelta(minutes=1)

        api_key = APIKey(
            account_id=account_id,
            user_id=user_id,
            name="Test Key",
            key_hash="hash",
            key_prefix="ldr_test12345",
            last_used_at=recent_time,
        )

        assert service.should_update_usage(api_key) is False
