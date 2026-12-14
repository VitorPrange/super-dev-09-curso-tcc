from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import MYSQL_TABLE_OPTS, Base
from app.models.enums import DocumentoVenda, FormaPagamento
from app.models.produto import Produto
from app.models.tipos import Centavos, Quantidade, enum_coluna


class Venda(Base):
    """P7. Nunca é apagada: o estorno gera movimentos e lançamento inversos."""

    __tablename__ = "venda"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    total: Mapped[Centavos]
    forma_pagamento: Mapped[FormaPagamento | None] = mapped_column(enum_coluna(FormaPagamento))  # D15
    observacao: Mapped[str | None] = mapped_column(String(300))  # quem comprou, fiado...
    parcelas: Mapped[int | None]  # só no crédito
    # Copiado da configuração ao vender; nulo nas vendas anteriores à opção.
    documento: Mapped[DocumentoVenda | None] = mapped_column(enum_coluna(DocumentoVenda))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    em: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)
    estornada_em: Mapped[datetime | None] = mapped_column(DateTime)
    estornada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    estorno_motivo: Mapped[str | None] = mapped_column(String(300))

    itens: Mapped[list["ItemVenda"]] = relationship(
        back_populates="venda", cascade="all, delete-orphan", order_by="ItemVenda.id"
    )


class ItemVenda(Base):
    __tablename__ = "item_venda"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    venda_id: Mapped[int] = mapped_column(ForeignKey("venda.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produto.id"), index=True)
    quantidade: Mapped[Quantidade]
    preco_unitario: Mapped[Centavos]  # preço de venda no momento da venda
    subtotal: Mapped[Centavos]

    venda: Mapped[Venda] = relationship(back_populates="itens")
    produto: Mapped[Produto] = relationship()
