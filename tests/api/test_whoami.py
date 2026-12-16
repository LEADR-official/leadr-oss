"""Integration tests for GET /v1/whoami."""

import json

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from leadr.accounts.domain.account import Account, AccountStatus
from leadr.accounts.domain.user import User
from leadr.accounts.services.repositories import AccountRepository
from leadr.accounts.services.user_service import UserService
from leadr.auth.domain.api_key import APIKey
from leadr.auth.services.api_key_crypto import API_KEY_LOOKUP_PREFIX_LENGTH
from leadr.auth.services.api_key_service import APIKeyService
from leadr.common.domain.ids import AccountID


async def _create_owner_with_key(
    db_session: AsyncSession,
) -> tuple[Account, User, APIKey, str]:
    """Create a regular account owner and return the account, user, key and plain key."""
    account_id = AccountID()
    suffix = str(account_id.uuid)[:8]
    account = await AccountRepository(db_session).create(
        Account(id=account_id, name="Whoami Corp", slug=f"whoami-{suffix}")
    )
    user = await UserService(db_session).create_user(
        account_id=account_id,
        email=f"whoami-{suffix}@example.com",
        display_name="Who Am I",
    )
    api_key, plain_key = await APIKeyService(db_session).create_api_key(
        account_id=account_id,
        user_id=user.id,
        name="Whoami Key",
        expires_at=None,
    )
    return account, user, api_key, plain_key


@pytest.mark.asyncio
class TestWhoAmI:
    """Test suite for GET /v1/whoami."""

    async def test_returns_callers_own_identity(
        self, client: AsyncClient, db_session: AsyncSession
    ):
        """Test that a regular user sees their own user, account and key."""
        account, user, api_key, plain_key = await _create_owner_with_key(db_session)

        response = await client.get("/whoami", headers={"leadr-api-key": plain_key})

        assert response.status_code == 200
        assert response.json() == {
            "user": {
                "id": str(user.id),
                "email": user.email,
                "display_name": "Who Am I",
                "super_admin": False,
            },
            "account": {"id": str(account.id), "name": "Whoami Corp", "slug": account.slug},
            "api_key": {
                "id": str(api_key.id),
                "name": "Whoami Key",
                "prefix": api_key.key_prefix,
                "expires_at": None,
            },
        }

    async def test_superadmin_sees_own_account(
        self, client: AsyncClient, db_session: AsyncSession, test_api_key: str
    ):
        """Test that a superadmin is told their own account, not some other account."""
        await _create_owner_with_key(db_session)  # another account exists

        response = await client.get("/whoami", headers={"leadr-api-key": test_api_key})

        assert response.status_code == 200
        body = response.json()
        assert body["user"]["super_admin"] is True
        assert body["account"]["name"] == "Test Account for Auth"

    async def test_response_contains_no_key_material(
        self, client: AsyncClient, db_session: AsyncSession
    ):
        """Test that only the non-secret lookup prefix is returned, never the key or hash."""
        _, _, api_key, plain_key = await _create_owner_with_key(db_session)

        response = await client.get("/whoami", headers={"leadr-api-key": plain_key})

        body = response.json()
        raw = json.dumps(body)
        assert plain_key not in raw
        assert plain_key[len(api_key.key_prefix) :] not in raw
        assert "hash" not in raw
        assert body["api_key"]["prefix"] == api_key.key_prefix
        assert len(body["api_key"]["prefix"]) == API_KEY_LOOKUP_PREFIX_LENGTH

    @pytest.mark.parametrize(
        "headers",
        [
            {},
            {"leadr-api-key": "ldr_not_a_real_key"},
            {"leadr-api-key": "ldr_" + "A" * 43},
        ],
    )
    async def test_rejects_missing_malformed_or_unknown_keys(
        self, client: AsyncClient, headers: dict[str, str]
    ):
        """Test that whoami requires a valid key like every admin endpoint."""
        response = await client.get("/whoami", headers=headers)

        assert response.status_code == 401

    async def test_revoked_key_is_rejected(self, client: AsyncClient, db_session: AsyncSession):
        """Test that a revoked key cannot ask who it is."""
        _, _, api_key, plain_key = await _create_owner_with_key(db_session)
        await APIKeyService(db_session).revoke_api_key(api_key.id)

        response = await client.get("/whoami", headers={"leadr-api-key": plain_key})

        assert response.status_code == 401

    async def test_suspended_account_gets_403(
        self, client: AsyncClient, db_session: AsyncSession, test_api_key: str
    ):
        """Test that a genuine key on a suspended account is told it is suspended."""
        account, _, _, plain_key = await _create_owner_with_key(db_session)
        await client.patch(
            f"/accounts/{account.id}",
            json={"status": AccountStatus.SUSPENDED.value},
            headers={"leadr-api-key": test_api_key},
        )

        response = await client.get("/whoami", headers={"leadr-api-key": plain_key})

        assert response.status_code == 403
