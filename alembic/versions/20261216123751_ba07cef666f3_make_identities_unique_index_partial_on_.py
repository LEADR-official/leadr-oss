"""make identities unique index partial on deleted_at

Revision ID: ba07cef666f3
Revises: 6c20909d2b77
Create Date: 2026-12-16 12:37:51.907179

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ba07cef666f3'
down_revision: Union[str, Sequence[str], None] = '6c20909d2b77'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_index('ix_identities_unique', table_name='identities')
    op.create_index(
        'ix_identities_unique',
        'identities',
        ['account_id', 'game_id', 'kind', 'external_key'],
        unique=True,
        postgresql_where=sa.text('deleted_at IS NULL'),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_identities_unique', table_name='identities')
    op.create_index(
        'ix_identities_unique',
        'identities',
        ['account_id', 'game_id', 'kind', 'external_key'],
        unique=True,
    )
