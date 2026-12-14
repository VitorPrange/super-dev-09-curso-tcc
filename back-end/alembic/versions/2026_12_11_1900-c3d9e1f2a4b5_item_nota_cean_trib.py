"""item_nota guarda o cEANTrib (código da unidade tributável)

Revision ID: c3d9e1f2a4b5
Revises: f10c4d87404a
Create Date: 2026-12-11 19:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'c3d9e1f2a4b5'
down_revision: Union[str, Sequence[str], None] = 'f10c4d87404a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Notas já importadas ficam sem o código (NULL): só as próximas trazem."""
    op.add_column('item_nota', sa.Column('c_ean_trib', sa.String(length=14), nullable=True))


def downgrade() -> None:
    op.drop_column('item_nota', 'c_ean_trib')
