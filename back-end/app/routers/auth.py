from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, StringConstraints
from sqlalchemy import or_, select

from app.database import DbSession
from app.models import Usuario
from app.schemas import Token, TrocarSenha, UsuarioSaida
from app.seguranca import UsuarioAtual, criar_token, gerar_hash, senha_confere

router = APIRouter(prefix="/api/auth", tags=["login"])


@router.post("/login")
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession
) -> Token:
    """X1. Recebe `username` e `password` como formulário (padrão OAuth2)."""
    login_informado = form.username.strip()
    usuario = db.scalar(
        select(Usuario).where(
            or_(Usuario.usuario == login_informado, Usuario.email == login_informado)
        )
    )
    if not senha_confere(form.password, usuario.senha_hash if usuario else None):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário ou senha incorretos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    assert usuario is not None
    usuario.acesso_anterior = usuario.ultimo_acesso
    usuario.ultimo_acesso = datetime.now()
    db.commit()
    return Token(access_token=criar_token(usuario))


@router.get("/eu")
def eu(usuario: UsuarioAtual) -> UsuarioSaida:
    return UsuarioSaida.model_validate(usuario)


@router.post("/trocar-senha", status_code=status.HTTP_204_NO_CONTENT)
def trocar_senha(dados: TrocarSenha, usuario: UsuarioAtual, db: DbSession) -> None:
    """C1, "trocar senha"."""
    if not senha_confere(dados.senha_atual, usuario.senha_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Senha atual incorreta")
    usuario.senha_hash = gerar_hash(dados.senha_nova)
    db.commit()


class Perfil(BaseModel):
    nome: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120, pattern=r"^$|^[^@\s]+@[^@\s]+\.[^@\s]+$")] | None = None


@router.put("/eu")
def alterar_perfil(dados: Perfil, usuario: UsuarioAtual, db: DbSession) -> UsuarioSaida:
    """C1, "Sua conta": nome e e-mail (o e-mail também serve para entrar)."""
    email = dados.email or None
    if email and db.scalar(select(Usuario.id).where(Usuario.email == email, Usuario.id != usuario.id)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "E-mail já usado")
    usuario.nome = dados.nome
    usuario.email = email
    db.commit()
    return UsuarioSaida.model_validate(usuario)
