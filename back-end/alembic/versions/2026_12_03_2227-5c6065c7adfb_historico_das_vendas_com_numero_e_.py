"""historico das vendas com numero e cliente

Revision ID: 5c6065c7adfb
Revises: 06f8536b3b12
Create Date: 2026-12-03 22:27:26.965267

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5c6065c7adfb'
down_revision: Union[str, Sequence[str], None] = '06f8536b3b12'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Reescreve o texto dos registros de venda já gravados no formato novo ("Venda nº 3 — Seu Luiz — 1 item —
    R$ 26,00 (Dinheiro)"), para a busca do histórico achar pelo nome do cliente. Os fatos não mudam: é o mesmo
    texto que a venda gera hoje, montado com os dados da própria venda."""
    from app.routers.vendas import NOME_FORMA, reais

    con = op.get_bind()
    vendas = {
        v.id: v for v in con.execute(sa.text(
            "SELECT v.id, v.total, v.forma_pagamento, v.parcelas, v.observacao, "
            "(SELECT COUNT(*) FROM item_venda i WHERE i.venda_id = v.id) AS itens FROM venda v"
        ))
    }
    registros = con.execute(sa.text(
        "SELECT id, descricao, entidade_id FROM registro_historico WHERE tipo = 'VENDA' AND entidade = 'venda'"
    )).all()
    for r in registros:
        v = vendas.get(r.entidade_id)
        if v is None:
            continue
        partes = [f"venda nº {v.id}" + ("" if v.itens else " só com valor")]
        if v.observacao:
            partes.append(v.observacao)
        if v.itens:
            partes.append(f"{v.itens} {'item' if v.itens == 1 else 'itens'}")
        forma = NOME_FORMA.get(v.forma_pagamento or "", "")
        if forma and v.parcelas and v.parcelas > 1:
            forma += f" em {v.parcelas}x"
        partes.append(reais(v.total) + (f" ({forma})" if forma else ""))
        texto = " — ".join(partes)
        novo = ("Estorno da " + texto) if "estornada" in r.descricao or r.descricao.startswith("Estorno") else texto[0].upper() + texto[1:]
        con.execute(sa.text("UPDATE registro_historico SET descricao = :d WHERE id = :i"), {"d": novo[:300], "i": r.id})


def downgrade() -> None:
    """Downgrade schema."""
    pass
