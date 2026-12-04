"""Login próprio: senha em hash (pwdlib/Argon2) e token JWT assinado pela API (PyJWT).
Segue o tutorial de segurança do FastAPI (OAuth2PasswordBearer)."""

from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash

from app.config import get_settings
from app.database import DbSession
from app.models import Usuario

ALGORITMO = "HS256"

_hasher = PasswordHash.recommended()
# Hash fixo para comparar quando o usuário não existe: o tempo de resposta
# fica igual e não dá para descobrir nomes de usuário pela demora.
_HASH_FALSO = _hasher.hash("senha-que-nao-existe")

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def gerar_hash(senha: str) -> str:
    return _hasher.hash(senha)


def senha_confere(senha: str, senha_hash: str | None) -> bool:
    if senha_hash is None:
        _hasher.verify(senha, _HASH_FALSO)
        return False
    return _hasher.verify(senha, senha_hash)


def _segredo() -> str:
    segredo = get_settings().jwt_secret
    if not segredo:
        raise RuntimeError("JWT_SECRET vazio no .env")
    return segredo


def criar_token(usuario: Usuario, manter: bool = False) -> str:
    """Sem "Manter conectado": 8 horas. Com: 30 dias (JWT_EXPIRA_DIAS_MANTER)."""
    config = get_settings()
    agora = datetime.now(UTC)
    validade = timedelta(days=config.jwt_expira_dias_manter) if manter else timedelta(minutes=config.jwt_expira_minutos)
    dados = {"sub": str(usuario.id), "iat": agora, "exp": agora + validade}
    if manter:
        dados["manter"] = True
    return jwt.encode(dados, _segredo(), ALGORITMO)


def token_manter(token: str) -> bool:
    """O token (já conferido) foi criado com "Manter conectado"? Usado para renovar sem perder a escolha."""
    try:
        return bool(jwt.decode(token, _segredo(), algorithms=[ALGORITMO]).get("manter"))
    except jwt.InvalidTokenError:
        return False


def agora_utc() -> datetime:
    """Para `senha_alterada_em`: UTC sem fuso e sem microssegundos (o DATETIME do MySQL guarda segundos)."""
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


def usuario_atual(token: Annotated[str, Depends(oauth2)], db: DbSession) -> Usuario:
    """Dependência das rotas protegidas: 401 se o token faltar, vencer ou for inválido."""
    erro = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Sessão expirada ou inválida. Entre de novo.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        dados = jwt.decode(token, _segredo(), algorithms=[ALGORITMO])
        usuario_id = int(dados["sub"])
        emitido = datetime.fromtimestamp(int(dados.get("iat", 0)), UTC).replace(tzinfo=None)
    except (jwt.InvalidTokenError, KeyError, ValueError, TypeError):
        raise erro from None

    usuario = db.get(Usuario, usuario_id)
    if usuario is None:
        raise erro
    # Senha trocada depois que o token foi emitido: a sessão antiga cai (ex.: alguém que sabia a senha).
    if usuario.senha_alterada_em is not None and emitido < usuario.senha_alterada_em:
        raise erro
    return usuario


UsuarioAtual = Annotated[Usuario, Depends(usuario_atual)]


# --- Limite de tentativas ------------------------------------------------------------------


class Limitador:
    """Limite simples de tentativas erradas por IP (login e recuperação de senha).
    Fica na memória do processo: basta para um servidor com um worker (como o agendador)."""

    def __init__(self, maximo: int, janela: timedelta) -> None:
        self.maximo = maximo
        self.janela = janela
        self._falhas: dict[str, list[datetime]] = {}

    def _recentes(self, chave: str) -> list[datetime]:
        limite = datetime.now(UTC) - self.janela
        recentes = [t for t in self._falhas.get(chave, []) if t > limite]
        self._falhas[chave] = recentes
        return recentes

    def conferir(self, chave: str) -> None:
        if len(self._recentes(chave)) >= self.maximo:
            minutos = int(self.janela.total_seconds() // 60)
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                f"Muitas tentativas erradas. Espere {minutos} minutos e tente de novo.",
            )

    def falhou(self, chave: str) -> None:
        self._recentes(chave).append(datetime.now(UTC))

    def limpar(self, chave: str | None = None) -> None:
        if chave is None:
            self._falhas.clear()
        else:
            self._falhas.pop(chave, None)


limite_login = Limitador(10, timedelta(minutes=15))
limite_recuperacao = Limitador(5, timedelta(minutes=15))  # pedidos de link e uso de link inválido
