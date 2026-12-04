"""parcela do_xml

Revision ID: 29f0005bd98c
Revises: be334bd0ef01
Create Date: 2026-12-03 17:53:07.674624

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '29f0005bd98c'
down_revision: Union[str, Sequence[str], None] = 'be334bd0ef01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Marca as parcelas que vieram no XML (cobr/dup); as adicionadas na revisão podem ser removidas."""
    op.add_column("parcela", sa.Column("do_xml", sa.Boolean(), server_default=sa.text("0"), nullable=False))
    op.execute("UPDATE parcela SET do_xml = 1 WHERE nota_id IS NOT NULL")


def downgrade() -> None:
    op.drop_column("parcela", "do_xml")
