"""código do produto na balança, para a venda ler a etiqueta de peso

Revision ID: a7b8c9d0e1f2
Revises: f6a7b8c9d0e1
Create Date: 2026-12-12 22:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a7b8c9d0e1f2'
down_revision: Union[str, Sequence[str], None] = 'f6a7b8c9d0e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('produto', sa.Column('codigo_balanca', sa.Integer(), nullable=True))
    op.create_unique_constraint(op.f('uq_produto_codigo_balanca'), 'produto', ['codigo_balanca'])


def downgrade() -> None:
    op.drop_constraint(op.f('uq_produto_codigo_balanca'), 'produto', type_='unique')
    op.drop_column('produto', 'codigo_balanca')
