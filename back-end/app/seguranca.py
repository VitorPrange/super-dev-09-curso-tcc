"""Login próprio: senha em hash (pwdlib/Argon2) e token JWT assinado pela API (PyJWT).
Segue o tutorial de segurança do FastAPI (OAuth2PasswordBearer)."""

import secrets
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


# --- "Esqueci minha senha" -------------------------------------------------------------
# Sistema de um usuário só, sem servidor de e-mail: no cadastro a API mostra UMA VEZ um
# código de recuperação (como os códigos de reserva do 2FA). Só o hash fica no banco.

_ALFABETO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # sem 0/O, 1/I/L: se confundem no papel


def gerar_codigo_recuperacao() -> str:
    """16 caracteres em 4 grupos (ex.: "K7QM-2XRA-9PTE-HW4C"), sorteados com `secrets`."""
    bruto = "".join(secrets.choice(_ALFABETO) for _ in range(16))
    return "-".join(bruto[i : i + 4] for i in range(0, 16, 4))


def normalizar_codigo(codigo: str) -> str:
    """Aceita minúsculas, espaços e hífens: compara só os 16 caracteres."""
    limpo = "".join(c for c in codigo.upper() if c.isalnum())
    return "-".join(limpo[i : i + 4] for i in range(0, len(limpo), 4))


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
limite_recuperacao = Limitador(5, timedelta(minutes=15))
