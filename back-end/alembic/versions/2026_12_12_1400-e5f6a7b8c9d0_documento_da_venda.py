"""documento da venda (NFC-e ou NF-e) na configuração e em cada venda

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-12-12 14:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e5f6a7b8c9d0'
down_revision: Union[str, Sequence[str], None] = 'd4e5f6a7b8c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('configuracao', sa.Column('documento_venda', sa.String(length=20), server_default='NFCE', nullable=False))
    # Vendas antigas ficam sem documento: foram feitas antes de existir a escolha.
    op.add_column('venda', sa.Column('documento', sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column('venda', 'documento')
    op.drop_column('configuracao', 'documento_venda')
