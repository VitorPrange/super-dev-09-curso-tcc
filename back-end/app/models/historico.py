from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import MYSQL_TABLE_OPTS, Base
from app.models.enums import MargemUsada, OrigemPreco, TipoHistorico
from app.models.tipos import Centavos, Custo, Percentual, enum_coluna


class RegistroHistorico(Base):
    """H1. Imutável. `antes` e `depois` guardam só os campos que mudaram."""

    __tablename__ = "registro_historico"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[TipoHistorico] = mapped_column(
        enum_coluna(TipoHistorico, 30), index=True
    )
    descricao: Mapped[str] = mapped_column(String(300))
    # O que foi afetado, para o "Ver detalhe": ("produto", 12), ("nota", 3)…
    entidade: Mapped[str | None] = mapped_column(String(30))
    entidade_id: Mapped[int | None]
    antes: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    depois: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    em: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), default=datetime.now, index=True
    )


class PrecoHistorico(Base):
    """P2, aba Preços: cada mudança do preço de venda de um produto."""

    __tablename__ = "preco_historico"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produto.id"), index=True)
    preco_anterior: Mapped[Centavos | None]
    preco_novo: Mapped[Centavos]
    custo: Mapped[Custo | None]
    margem_usada: Mapped[MargemUsada | None] = mapped_column(enum_coluna(MargemUsada))
    margem_percentual: Mapped[Percentual | None]
    origem: Mapped[OrigemPreco] = mapped_column(enum_coluna(OrigemPreco))
    nota_id: Mapped[int | None] = mapped_column(index=True)  # FK na migração da nota
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    em: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), default=datetime.now
    )
