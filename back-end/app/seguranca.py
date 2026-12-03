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


def criar_token(usuario: Usuario) -> str:
    expira = datetime.now(UTC) + timedelta(minutes=get_settings().jwt_expira_minutos)
    return jwt.encode({"sub": str(usuario.id), "exp": expira}, _segredo(), ALGORITMO)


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
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise erro from None

    usuario = db.get(Usuario, usuario_id)
    if usuario is None:
        raise erro
    return usuario


UsuarioAtual = Annotated[Usuario, Depends(usuario_atual)]
