"""pix na configuração (chave, nome e cidade para o QR code da venda)

Revision ID: d4e5f6a7b8c9
Revises: c3d9e1f2a4b5
Create Date: 2026-12-11 20:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4e5f6a7b8c9'
down_revision: Union[str, Sequence[str], None] = 'c3d9e1f2a4b5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('configuracao', sa.Column('pix_tipo_chave', sa.String(length=10), nullable=True))
    op.add_column('configuracao', sa.Column('pix_chave', sa.String(length=77), nullable=True))
    op.add_column('configuracao', sa.Column('pix_nome', sa.String(length=25), nullable=True))
    op.add_column('configuracao', sa.Column('pix_cidade', sa.String(length=15), nullable=True))


def downgrade() -> None:
    op.drop_column('configuracao', 'pix_cidade')
    op.drop_column('configuracao', 'pix_nome')
    op.drop_column('configuracao', 'pix_chave')
    op.drop_column('configuracao', 'pix_tipo_chave')
