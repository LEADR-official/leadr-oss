"""Tests for IdentityRepository."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from leadr.accounts.adapters.orm import AccountORM
from leadr.auth.domain.identity import Identity, IdentityKind
from leadr.auth.services.repositories import IdentityRepository
from leadr.common.domain.ids import AccountID, GameID
from leadr.games.adapters.orm import GameORM


@pytest.mark.asyncio
class TestIdentityRepository:
    """Test suite for IdentityRepository."""

    async def test_soft_deleted_identity_does_not_block_recreation(
        self, db_session: AsyncSession, account_orm: AccountORM, game_orm: GameORM
    ):
        """A soft-deleted identity frees its unique key so the same device can get a new one."""
        repository = IdentityRepository(db_session)
        key = {
            "account_id": AccountID(account_orm.id),
            "game_id": GameID(game_orm.id),
            "kind": IdentityKind.DEVICE,
            "external_key": "fp_soft_deleted",
        }

        original = await repository.create(Identity(**key))
        await repository.delete(original.id)

        recreated = await repository.create(Identity(**key))

        assert recreated.id != original.id
        found = await repository.get_by_external_key(**key)
        assert found is not None
        assert found.id == recreated.id
