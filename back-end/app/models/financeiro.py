from datetime import date

from sqlalchemy import Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import MYSQL_TABLE_OPTS, Base
from app.models.enums import FormaPagamento, OrigemLancamento, TipoLancamento
from app.models.tipos import Centavos, CriadoEm, enum_coluna


class Lancamento(Base):
    """Entrada ou saída de dinheiro (3.8). Nada é editado nem apagado:
    erro se corrige com estorno (lançamento inverso) ou novo lançamento."""

    __tablename__ = "lancamento"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[TipoLancamento] = mapped_column(enum_coluna(TipoLancamento), index=True)
    valor: Mapped[Centavos]  # sempre positivo; o tipo diz se entra ou sai
    data: Mapped[date] = mapped_column(Date, index=True)
    descricao: Mapped[str] = mapped_column(String(200))
    categoria: Mapped[str] = mapped_column(String(40))  # Vendas, Fornecedores, Energia…
    forma_pagamento: Mapped[FormaPagamento | None] = mapped_column(enum_coluna(FormaPagamento))
    origem: Mapped[OrigemLancamento] = mapped_column(enum_coluna(OrigemLancamento), index=True)
    venda_id: Mapped[int | None] = mapped_column(ForeignKey("venda.id"), index=True)
    parcela_id: Mapped[int | None] = mapped_column(ForeignKey("parcela.id"), index=True)
    estorno_de_id: Mapped[int | None] = mapped_column(ForeignKey("lancamento.id"), unique=True)
    observacao: Mapped[str | None] = mapped_column(String(300))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    criado_em: Mapped[CriadoEm]
