"""Toda mudança de saldo passa por aqui: atualiza produto.estoque_atual e grava a
movimentação com o saldo depois. Sem commit (fica na transação de quem chama)."""

from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import Configuracao, MovimentoEstoque, Produto, Usuario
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


# Unidades medidas (a granel): continuam aceitando decimais mesmo com "só números inteiros" ligado.
UNIDADES_FRACIONADAS = {"KG", "G", "L", "LT", "ML", "M", "M2", "M3", "CM"}


def conferir_inteiro(config: Configuracao, produto: Produto, quantidade: Decimal) -> None:
    """Configurações > Estoque e vendas > "Quantidades só em números inteiros"."""
    if not config.quantidade_inteira or produto.unidade_venda.upper() in UNIDADES_FRACIONADAS:
        return
    if Decimal(quantidade) != Decimal(quantidade).to_integral_value():
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"{produto.nome} ({produto.unidade_venda}) só aceita número inteiro. "
            "Para usar decimais, desligue \"Quantidades só em números inteiros\" em Configurações > Estoque e vendas.",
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
