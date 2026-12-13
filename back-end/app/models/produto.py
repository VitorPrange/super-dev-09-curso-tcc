from decimal import Decimal

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import MYSQL_TABLE_OPTS, Base
from app.models.enums import OrigemMarcaRestrita
from app.models.tipos import (
    AtualizadoEm,
    Centavos,
    CriadoEm,
    Custo,
    Percentual,
    Quantidade,
    enum_coluna,
)


class Categoria(Base):
    """C3. Não é excluída enquanto tiver produtos; só desativada."""

    __tablename__ = "categoria"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(60), unique=True)
    ativa: Mapped[bool] = mapped_column(default=True)
    criado_em: Mapped[CriadoEm]

    produtos: Mapped[list["Produto"]] = relationship(back_populates="categoria")


class Produto(Base):
    """P1–P3. O estoque atual é mantido aqui e só muda por movimentação."""

    __tablename__ = "produto"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120), index=True)
    categoria_id: Mapped[int] = mapped_column(ForeignKey("categoria.id"))
    unidade_venda: Mapped[str] = mapped_column(String(6), default="UN")  # uCom
    preco_venda: Mapped[Centavos]
    ultimo_custo: Mapped[Custo | None]
    estoque_atual: Mapped[Quantidade] = mapped_column(default=Decimal("0"))
    estoque_minimo: Mapped[Quantidade] = mapped_column(default=Decimal("0"))
    # Único no banco; NULL pode repetir (produto sem código).
    codigo_barras: Mapped[str | None] = mapped_column(String(14), unique=True)
    # Número do produto na balança: vem dentro da etiqueta de peso (servicos/balanca.py).
    codigo_balanca: Mapped[int | None] = mapped_column(unique=True)
    ncm: Mapped[str | None] = mapped_column(String(8))

    # Venda restrita (C8, D14): a marca MANUAL vence as regras automáticas.
    restrita: Mapped[bool] = mapped_column(default=False, index=True)
    restrita_origem: Mapped[OrigemMarcaRestrita | None] = mapped_column(
        enum_coluna(OrigemMarcaRestrita)
    )
    restrita_motivo: Mapped[str | None] = mapped_column(String(200))

    observacoes: Mapped[str | None] = mapped_column(Text)
    ativo: Mapped[bool] = mapped_column(default=True)
    criado_em: Mapped[CriadoEm]
    atualizado_em: Mapped[AtualizadoEm]

    categoria: Mapped[Categoria] = relationship(back_populates="produtos")
    # Pôr None remove a linha (destravar / voltar à margem global).
    preco_travado: Mapped["PrecoTravado | None"] = relationship(
        back_populates="produto", cascade="all, delete-orphan"
    )
    margem_individual: Mapped["MargemIndividual | None"] = relationship(
        back_populates="produto", cascade="all, delete-orphan"
    )


class PrecoTravado(Base):
    """C2, aba 2. Produto travado não recebe sugestão de preço."""

    __tablename__ = "preco_travado"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produto.id"), unique=True)
    preco: Mapped[Centavos]
    travado_em: Mapped[CriadoEm]

    produto: Mapped[Produto] = relationship(back_populates="preco_travado")


class MargemIndividual(Base):
    """C2, aba 3. Vence a margem da nota e a global; perde para o preço travado."""

    __tablename__ = "margem_individual"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produto.id"), unique=True)
    percentual: Mapped[Percentual]
    definida_em: Mapped[AtualizadoEm]  # muda ao editar o percentual

    produto: Mapped[Produto] = relationship(back_populates="margem_individual")
