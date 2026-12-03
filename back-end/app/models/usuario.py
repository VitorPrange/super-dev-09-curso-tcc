from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import MYSQL_TABLE_OPTS, Base
from app.models.tipos import CriadoEm


class Usuario(Base):
    """Usuário único da loja (D13). Criado pela tela de cadastro (só quando não há nenhum)
    ou pelo script scripts/criar_usuario.py."""

    __tablename__ = "usuario"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario: Mapped[str] = mapped_column(String(60), unique=True)
    nome: Mapped[str] = mapped_column(String(120), default="")
    email: Mapped[str | None] = mapped_column(String(120))
    senha_hash: Mapped[str] = mapped_column(String(255))  # Argon2, via pwdlib
    # "Esqueci minha senha": código mostrado uma vez no cadastro; guardado só o hash (Argon2).
    codigo_recuperacao_hash: Mapped[str | None] = mapped_column(String(255))
    # Base do aviso "N notas novas desde seu último acesso" (mapa 3.9).
    ultimo_acesso: Mapped[datetime | None] = mapped_column(DateTime)
    acesso_anterior: Mapped[datetime | None] = mapped_column(DateTime)  # o login troca: anterior ← último
    avisos_lidos_em: Mapped[datetime | None] = mapped_column(DateTime)  # sino (X4): "marcar como lidos"
    criado_em: Mapped[CriadoEm]
