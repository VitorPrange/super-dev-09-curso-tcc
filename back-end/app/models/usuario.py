from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import MYSQL_TABLE_OPTS, Base
from app.models.tipos import CriadoEm


class Usuario(Base):
    """Conta de acesso ao Pet Agro. Criada pela tela "Criar conta" (X1) ou pelo script scripts/criar_usuario.py."""

    __tablename__ = "usuario"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario: Mapped[str] = mapped_column(String(60), unique=True)
    nome: Mapped[str] = mapped_column(String(120), default="")
    # Também serve para entrar e para receber o link de "Esqueci minha senha".
    email: Mapped[str | None] = mapped_column(String(120), unique=True)
    senha_hash: Mapped[str] = mapped_column(String(255))  # Argon2, via pwdlib
    # Tokens (JWT) emitidos antes disto deixam de valer: trocar a senha encerra as outras sessões.
    senha_alterada_em: Mapped[datetime | None] = mapped_column(DateTime)
    # Base do aviso "N notas novas desde seu último acesso" (mapa 3.9).
    ultimo_acesso: Mapped[datetime | None] = mapped_column(DateTime)
    acesso_anterior: Mapped[datetime | None] = mapped_column(DateTime)  # o login troca: anterior ← último
    avisos_lidos_em: Mapped[datetime | None] = mapped_column(DateTime)  # sino (X4): "marcar como lidos"
    criado_em: Mapped[CriadoEm]


class TokenSenha(Base):
    """Link de "Esqueci minha senha". Guarda só o SHA-256 do token (o token em si vai só no e-mail).
    Vale 1 hora e uma vez; pedir outro link ou trocar a senha invalida os anteriores."""

    __tablename__ = "token_senha"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expira_em: Mapped[datetime] = mapped_column(DateTime)
    usado_em: Mapped[datetime | None] = mapped_column(DateTime)
    criado_em: Mapped[CriadoEm]
