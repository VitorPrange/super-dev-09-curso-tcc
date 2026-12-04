from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import MYSQL_TABLE_OPTS, Base
from app.models.enums import TipoMovimento
from app.models.produto import Produto
from app.models.tipos import Quantidade, enum_coluna


class MovimentoEstoque(Base):
    """P4. Nunca é editado nem apagado: erro se corrige com ajuste ou estorno."""

    __tablename__ = "movimento_estoque"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produto.id"), index=True)
    tipo: Mapped[TipoMovimento] = mapped_column(enum_coluna(TipoMovimento), index=True)
    quantidade: Mapped[Quantidade]  # + entra, − sai
    saldo_apos: Mapped[Quantidade]
    motivo: Mapped[str | None] = mapped_column(String(30))  # ajuste: Contagem, Perda…
    observacao: Mapped[str | None] = mapped_column(String(300))
    # Origem. A chave estrangeira da venda entra na migração que cria a venda.
    nota_id: Mapped[int | None] = mapped_column(ForeignKey("nota.id"), index=True)
    venda_id: Mapped[int | None] = mapped_column(ForeignKey("venda.id"), index=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    em: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), default=datetime.now, index=True
    )

    produto: Mapped[Produto] = relationship()
