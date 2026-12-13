"""endereço da loja em campos separados (CEP, rua, número, complemento, bairro, cidade)

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-12-12 20:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f6a7b8c9d0e1'
down_revision: Union[str, Sequence[str], None] = 'e5f6a7b8c9d0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NOVAS = (('cep_loja', 8), ('numero_loja', 10), ('complemento_loja', 60), ('bairro_loja', 60), ('cidade_loja', 60))


def upgrade() -> None:
    # O endereço que já estava escrito continua, inteiro, no campo da rua: separar por adivinhação poderia errar.
    op.alter_column('configuracao', 'endereco_loja', new_column_name='rua_loja', existing_type=sa.String(length=255), existing_nullable=True)
    for nome, tamanho in NOVAS:
        op.add_column('configuracao', sa.Column(nome, sa.String(length=tamanho), nullable=True))


def downgrade() -> None:
    op.execute(
        "UPDATE configuracao SET rua_loja = NULLIF(LEFT("
        "CONCAT_WS(', ', rua_loja, numero_loja, complemento_loja, bairro_loja, cidade_loja, cep_loja), 255), '')"
    )
    for nome, _ in reversed(NOVAS):
        op.drop_column('configuracao', nome)
    op.alter_column('configuracao', 'rua_loja', new_column_name='endereco_loja', existing_type=sa.String(length=255), existing_nullable=True)
