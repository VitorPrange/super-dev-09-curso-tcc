from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import MYSQL_TABLE_OPTS, Base
from app.models.tipos import AtualizadoEm


class Abreviacao(Base):
    """Abreviação que os fornecedores usam nos nomes das notas e a palavra que a loja usa ("WHI" → "WHISKAS").
    Aprendida quando a pessoa cadastra ou renomeia um produto; usada para sugerir o nome no cadastro rápido."""

    __tablename__ = "abreviacao"
    __table_args__ = (MYSQL_TABLE_OPTS,)

    id: Mapped[int] = mapped_column(primary_key=True)
    curta: Mapped[str] = mapped_column(String(20), unique=True)
    longa: Mapped[str] = mapped_column(String(60))
    vezes: Mapped[int] = mapped_column(default=1)  # quantas vezes a pessoa fez essa troca
    atualizado_em: Mapped[AtualizadoEm]
