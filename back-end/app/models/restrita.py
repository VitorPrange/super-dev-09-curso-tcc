from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import MYSQL_TABLE_OPTS, Base
from app.models.enums import TipoRegraRestrita
from app.models.tipos import CriadoEm, enum_coluna


class RegraRestrita(Base):
    """Um valor de uma regra de C8: um NCM, um id de categoria, um código da
    lista, uma palavra ou um id de fornecedor. O liga/desliga de cada tipo
    fica em Configuracao."""

    __tablename__ = "regra_restrita"
    __table_args__ = (UniqueConstraint("tipo", "valor"), MYSQL_TABLE_OPTS)

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[TipoRegraRestrita] = mapped_column(enum_coluna(TipoRegraRestrita))
    valor: Mapped[str] = mapped_column(String(120))
    criado_em: Mapped[CriadoEm]
