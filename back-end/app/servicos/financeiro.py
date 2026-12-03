"""Lançamentos do financeiro (3.8). Nada aqui dá commit."""

from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Lancamento, Usuario
from app.models.enums import FormaPagamento, OrigemLancamento, TipoLancamento

CATEGORIAS_PADRAO = ["Vendas", "Fornecedores", "Energia", "Água", "Aluguel", "Salários", "Impostos", "Outros"]


def lancar(
    db: Session,
    tipo: TipoLancamento,
    valor: int,
    descricao: str,
    categoria: str,
    origem: OrigemLancamento,
    usuario: Usuario | None,
    *,
    data: date | None = None,
    forma: FormaPagamento | None = None,
    venda_id: int | None = None,
    parcela_id: int | None = None,
    observacao: str | None = None,
) -> Lancamento:
    lanc = Lancamento(
        tipo=tipo, valor=valor, descricao=descricao[:200], categoria=categoria[:40], origem=origem,
        data=data or date.today(), forma_pagamento=forma, venda_id=venda_id, parcela_id=parcela_id,
        observacao=observacao, usuario_id=usuario.id if usuario else None,
    )
    db.add(lanc)
    db.flush()
    return lanc


def estornar(db: Session, original: Lancamento, motivo: str, usuario: Usuario | None) -> Lancamento:
    """Lançamento inverso (mesmo valor, tipo trocado). Um lançamento só é estornado uma vez."""
    if original.origem is OrigemLancamento.ESTORNO:
        raise HTTPException(status.HTTP_409_CONFLICT, "Um estorno não pode ser estornado")
    if db.scalar(select(Lancamento.id).where(Lancamento.estorno_de_id == original.id)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Este lançamento já foi estornado")
    inverso = TipoLancamento.DESPESA if original.tipo is TipoLancamento.RECEITA else TipoLancamento.RECEITA
    lanc = Lancamento(
        tipo=inverso, valor=original.valor, descricao=f"Estorno: {original.descricao}"[:200],
        categoria=original.categoria, origem=OrigemLancamento.ESTORNO, data=date.today(),
        forma_pagamento=original.forma_pagamento, venda_id=original.venda_id, parcela_id=original.parcela_id,
        estorno_de_id=original.id, observacao=motivo[:300] if motivo else None,
        usuario_id=usuario.id if usuario else None,
    )
    db.add(lanc)
    db.flush()
    return lanc
