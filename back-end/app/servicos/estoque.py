"""Toda mudança de saldo passa por aqui: atualiza produto.estoque_atual e grava a
movimentação com o saldo depois. Sem commit (fica na transação de quem chama)."""

from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import MovimentoEstoque, Produto, Usuario
from app.models.enums import TipoMovimento


class SaldoInsuficiente(HTTPException):
    def __init__(self, produto: Produto, pedido: Decimal):
        super().__init__(
            status.HTTP_409_CONFLICT,
            {
                "mensagem": f"Saldo insuficiente de {produto.nome}",
                "produto_id": produto.id,
                "saldo": float(produto.estoque_atual),
                "pedido": float(pedido),
            },
        )


def movimentar(
    db: Session,
    produto: Produto,
    tipo: TipoMovimento,
    quantidade: Decimal,
    usuario: Usuario | None,
    *,
    permitir_negativo: bool = True,
    motivo: str | None = None,
    observacao: str | None = None,
    nota_id: int | None = None,
    venda_id: int | None = None,
) -> MovimentoEstoque:
    """`quantidade` com sinal: positiva entra, negativa sai."""
    novo_saldo = produto.estoque_atual + quantidade
    if quantidade < 0 and novo_saldo < 0 and not permitir_negativo:
        raise SaldoInsuficiente(produto, -quantidade)
    produto.estoque_atual = novo_saldo
    db.flush()
    movimento = MovimentoEstoque(
        produto_id=produto.id,
        tipo=tipo,
        quantidade=quantidade,
        saldo_apos=novo_saldo,
        motivo=motivo,
        observacao=observacao,
        nota_id=nota_id,
        venda_id=venda_id,
        usuario_id=usuario.id if usuario else None,
    )
    db.add(movimento)
    return movimento
