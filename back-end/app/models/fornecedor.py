from decimal import Decimal

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import MYSQL_TABLE_OPTS, Base
from app.models.produto import Produto
from app.models.tipos import CriadoEm, Custo, Fator


class Fornecedor(Base):
    """S1, S2. Criado sozinho na primeira nota de um emitente (pelo CNPJ)."""

    __tablename__ = "fornecedor"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))  # xNome do emitente
    apelido: Mapped[str | None] = mapped_column(String(60))
    cnpj: Mapped[str] = mapped_column(String(14), unique=True)
    criado_em: Mapped[CriadoEm]

    vinculos: Mapped[list["Vinculo"]] = relationship(back_populates="fornecedor")


class Vinculo(Base):
    """Código do produto no fornecedor (cProd) → produto da loja (mapa 3.5).

    custo unitário = vUnCom ÷ fator; quantidade no estoque = qCom × fator.
    """

    __tablename__ = "vinculo"
    __table_args__ = (
        UniqueConstraint("fornecedor_id", "codigo_fornecedor"),
        MYSQL_TABLE_OPTS,
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("fornecedor.id"))
    codigo_fornecedor: Mapped[str] = mapped_column(String(60))  # cProd
    produto_id: Mapped[int] = mapped_column(ForeignKey("produto.id"), index=True)
    fator_conversao: Mapped[Fator] = mapped_column(default=Decimal("1"))
    ultimo_custo: Mapped[Custo | None]
    criado_em: Mapped[CriadoEm]

    fornecedor: Mapped[Fornecedor] = relationship(back_populates="vinculos")
    produto: Mapped[Produto] = relationship()
