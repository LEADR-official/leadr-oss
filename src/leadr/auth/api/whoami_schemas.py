"""API schemas for the whoami endpoint."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from leadr.accounts.domain.account import Account
from leadr.accounts.domain.user import User
from leadr.auth.domain.api_key import APIKey
from leadr.common.domain.ids import AccountID, APIKeyID, UserID


class WhoAmIUser(BaseModel):
    """The authenticated user."""

    model_config = ConfigDict(extra="forbid")

    id: UserID = Field(description="ID of the authenticated user")
    email: str = Field(description="Email address of the authenticated user")
    display_name: str = Field(description="Display name of the authenticated user")
    super_admin: bool = Field(description="Whether the user has superadmin privileges")


class WhoAmIAccount(BaseModel):
    """The account the request acts as (the API key's own account)."""

    model_config = ConfigDict(extra="forbid")

    id: AccountID = Field(description="ID of the API key's account")
    name: str = Field(description="Name of the API key's account")
    slug: str = Field(description="URL slug of the API key's account")


class WhoAmIAPIKey(BaseModel):
    """Non-secret metadata about the API key used for the request.

    Includes the non-secret lookup prefix the API already exposes for key
    identification, but never the key itself or its hash.
    """

    model_config = ConfigDict(extra="forbid")

    id: APIKeyID = Field(description="ID of the API key used for this request")
    name: str = Field(description="Human-readable name of the API key")
    prefix: str = Field(
        description="Non-secret lookup prefix for identification (first 14 characters)"
    )
    expires_at: datetime | None = Field(
        default=None, description="Expiration timestamp (UTC), or null if never expires"
    )


class WhoAmIResponse(BaseModel):
    """Identity of the caller, as resolved from their API key."""

    model_config = ConfigDict(extra="forbid")

    user: WhoAmIUser
    account: WhoAmIAccount
    api_key: WhoAmIAPIKey

    @classmethod
    def from_domain(cls, user: User, account: Account, api_key: APIKey) -> "WhoAmIResponse":
        """Build the response from the authenticated principal's domain entities."""
        return cls(
            user=WhoAmIUser(
                id=user.id,
                email=user.email,
                display_name=user.display_name,
                super_admin=user.super_admin,
            ),
            account=WhoAmIAccount(id=account.id, name=account.name, slug=account.slug),
            api_key=WhoAmIAPIKey(
                id=api_key.id,
                name=api_key.name,
                prefix=api_key.key_prefix,
                expires_at=api_key.expires_at,
            ),
        )
