"""Aprende as abreviações com o que já está no banco: para cada produto ligado a um fornecedor, compara o nome
que veio na última nota ("WHI SACHE AD ATUM 20X85G") com o nome do produto ("WHISKAS SACHE ADULTO ATUM").

Uso (na pasta back-end, com o .venv ativo):  python -m scripts.aprender_abreviacoes
Pode rodar de novo: só reforça o que já sabe.
"""

import sys

from sqlalchemy import select

from app.database import SessionLocal
from app.models import ItemNota, Nota, Produto, Vinculo
from app.servicos import abreviacao


def main() -> int:
    with SessionLocal() as db:
        aprendidas: dict[str, str] = {}
        for v in db.scalars(select(Vinculo)):
            x_prod = db.scalar(
                select(ItemNota.x_prod).join(Nota, Nota.id == ItemNota.nota_id)
                .where(Nota.fornecedor_id == v.fornecedor_id, ItemNota.c_prod == v.codigo_fornecedor)
                .order_by(ItemNota.id.desc()).limit(1)
            )
            produto = db.get(Produto, v.produto_id)
            if x_prod and produto:
                aprendidas.update(abreviacao.aprender(db, x_prod, produto.nome))
                db.flush()
        db.commit()
    for curta, longa in sorted(aprendidas.items()):
        print(f"{curta} → {longa}")
    print(f"{len(aprendidas)} abreviações aprendidas.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
