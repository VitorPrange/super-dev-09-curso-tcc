"""nomes de produto, unidades e apelidos de fornecedor em maiusculas

Revision ID: b7e2c4a9d311
Revises: 81a1ec3f328f
Create Date: 2026-12-11 18:30:00

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'b7e2c4a9d311'
down_revision: Union[str, Sequence[str], None] = '81a1ec3f328f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Só dados: a partir daqui a API já grava em maiúsculas (como as categorias)."""
    op.execute("UPDATE produto SET nome = UPPER(nome), unidade_venda = UPPER(unidade_venda)")
    op.execute("UPDATE fornecedor SET apelido = UPPER(apelido) WHERE apelido IS NOT NULL")


def downgrade() -> None:
    """Não há como saber como cada nome era escrito antes; nada a desfazer."""
