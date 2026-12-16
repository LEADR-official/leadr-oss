"""API route describing the authenticated caller."""

from fastapi import APIRouter

from leadr.accounts.services.dependencies import AccountServiceDep
from leadr.auth.api.whoami_schemas import WhoAmIResponse
from leadr.auth.dependencies import AdminAuthContextDep

router = APIRouter()


@router.get("/whoami", response_model=WhoAmIResponse)
async def whoami(auth: AdminAuthContextDep, account_service: AccountServiceDep) -> WhoAmIResponse:
    """Describe the user, account and API key behind this request.

    Lets clients confirm a key works and learn which account it acts as in a
    single call. Never returns key material: the caller already holds the key.

    Returns:
        WhoAmIResponse for the authenticated principal.

    Raises:
        401: API key missing, malformed, unknown, revoked or expired.
        403: The key's user or account is suspended.
    """
    account = await account_service.get_by_id_or_raise(auth.account_id)
    return WhoAmIResponse.from_domain(user=auth.user, account=account, api_key=auth.api_key)
