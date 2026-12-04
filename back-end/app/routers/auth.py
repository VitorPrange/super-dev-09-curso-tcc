"""X1: entrar, criar conta e "Esqueci minha senha" (link por e-mail), como em qualquer sistema.

As três telas ficam sempre disponíveis, sem depender de haver ou não usuário no banco.
"""

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, StringConstraints
from sqlalchemy import or_, select, update

from app.config import get_settings
from app.database import DbSession
from app.models import TokenSenha, Usuario
from app.models.enums import TipoHistorico
from app.schemas import Token, TrocarSenha, UsuarioSaida
from app.seguranca import (
    UsuarioAtual, agora_utc, criar_token, gerar_hash, limite_login, limite_recuperacao, oauth2, senha_confere, token_manter,
)
from app.servicos import email, historico

router = APIRouter(prefix="/api/auth", tags=["login"])

VALIDADE_LINK = timedelta(hours=1)

Senha = Annotated[str, StringConstraints(min_length=8, max_length=128)]
Email = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=3, max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
NomeUsuario = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=60, pattern=r"^[A-Za-z0-9._-]+$")]
Nome = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


def _ip(request: Request) -> str:
    return request.client.host if request.client else "?"


def _por_login(db: DbSession, login: str) -> Usuario | None:
    login = login.strip()
    return db.scalar(select(Usuario).where(or_(Usuario.usuario == login, Usuario.email == login.lower())))


@router.post("/login")
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession, request: Request,
    manter: Annotated[bool, Form()] = False,
) -> Token:
    """Recebe `username` (usuário ou e-mail) e `password` como formulário (padrão OAuth2).
    `manter=true` ("Manter conectado") dá uma sessão de 30 dias em vez de 8 horas."""
    limite_login.conferir(_ip(request))
    usuario = _por_login(db, form.username)
    if not senha_confere(form.password, usuario.senha_hash if usuario else None):
        limite_login.falhou(_ip(request))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário ou senha incorretos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    assert usuario is not None
    limite_login.limpar(_ip(request))
    usuario.acesso_anterior = usuario.ultimo_acesso
    usuario.ultimo_acesso = datetime.now()
    db.commit()
    return Token(access_token=criar_token(usuario, manter))


# --- Criar conta --------------------------------------------------------------------------


class Cadastro(BaseModel):
    nome: Nome
    usuario: NomeUsuario
    email: Email
    senha: Senha


@router.post("/cadastro", status_code=status.HTTP_201_CREATED)
def cadastrar(dados: Cadastro, db: DbSession) -> Token:
    """Cria a conta e já entra (devolve o token). Usuário e e-mail não podem repetir."""
    if db.scalar(select(Usuario.id).where(Usuario.usuario == dados.usuario)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Este usuário já existe. Escolha outro.")
    if db.scalar(select(Usuario.id).where(Usuario.email == dados.email)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma conta com este e-mail. Entre ou use \"Esqueci minha senha\".")
    usuario = Usuario(usuario=dados.usuario, nome=dados.nome, email=dados.email, senha_hash=gerar_hash(dados.senha),
                      ultimo_acesso=datetime.now())
    db.add(usuario)
    db.flush()
    historico.registrar(db, TipoHistorico.CONFIGURACAO, f"Conta criada: {dados.usuario}", usuario,
                        entidade="usuario", entidade_id=usuario.id)
    db.commit()
    return Token(access_token=criar_token(usuario, manter=True))  # quem acabou de criar a conta fica conectado


# --- Esqueci minha senha --------------------------------------------------------------------


def _hash_token(token: str) -> str:
    # Token de 256 bits aleatórios: SHA-256 basta (não é senha escolhida por gente) e permite buscar pelo hash.
    return hashlib.sha256(token.encode()).hexdigest()


class PedidoLink(BaseModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=120)]


class Mensagem(BaseModel):
    mensagem: str


RESPOSTA_PEDIDO = ("Se este e-mail tiver uma conta, enviamos um link para criar uma senha nova. "
                   "Ele vale por 1 hora. Confira também a caixa de spam.")


@router.post("/esqueci-senha")
def esqueci_senha(dados: PedidoLink, db: DbSession, request: Request) -> Mensagem:
    """Manda o link por e-mail. A resposta é a mesma com ou sem conta, para não revelar quais e-mails existem."""
    limite_recuperacao.conferir(_ip(request))
    limite_recuperacao.falhou(_ip(request))  # conta todo pedido: evita usar a tela para mandar e-mail em massa
    usuario = db.scalar(select(Usuario).where(Usuario.email == dados.email))
    if usuario is None or not usuario.email:
        return Mensagem(mensagem=RESPOSTA_PEDIDO)

    agora = datetime.now()
    db.execute(update(TokenSenha).where(TokenSenha.usuario_id == usuario.id, TokenSenha.usado_em.is_(None)).values(usado_em=agora))
    token = secrets.token_urlsafe(32)
    db.add(TokenSenha(usuario_id=usuario.id, token_hash=_hash_token(token), expira_em=agora + VALIDADE_LINK))
    db.commit()

    link = f"{get_settings().front_url.rstrip('/')}/redefinir-senha?token={token}"
    email.enviar(
        usuario.email, "PAM Agro — criar uma senha nova",
        f"Olá, {usuario.nome or usuario.usuario}.\n\n"
        f"Alguém (provavelmente você) pediu para trocar a senha do PAM Agro. Para criar uma senha nova, abra:\n\n{link}\n\n"
        "O link vale por 1 hora e só pode ser usado uma vez. Se não foi você, ignore este e-mail: a senha atual continua valendo.\n",
    )
    return Mensagem(mensagem=RESPOSTA_PEDIDO)


def _token_valido(db: DbSession, token: str) -> TokenSenha | None:
    registro = db.scalar(select(TokenSenha).where(TokenSenha.token_hash == _hash_token(token)))
    if registro is None or registro.usado_em is not None or registro.expira_em < datetime.now():
        return None
    return registro


class ConferirLink(BaseModel):
    valido: bool
    usuario: str | None = None


@router.get("/redefinir-senha")
def conferir_link(token: str, db: DbSession) -> ConferirLink:
    """A tela confere o link antes de pedir a senha nova (link vencido mostra o aviso logo de cara)."""
    registro = _token_valido(db, token)
    if registro is None:
        return ConferirLink(valido=False)
    usuario = db.get(Usuario, registro.usuario_id)
    return ConferirLink(valido=True, usuario=usuario.usuario if usuario else None)


class Redefinir(BaseModel):
    token: Annotated[str, StringConstraints(min_length=10, max_length=200)]
    senha_nova: Senha


@router.post("/redefinir-senha")
def redefinir_senha(dados: Redefinir, db: DbSession, request: Request) -> Mensagem:
    limite_recuperacao.conferir(_ip(request))
    registro = _token_valido(db, dados.token)
    usuario = db.get(Usuario, registro.usuario_id) if registro else None
    if registro is None or usuario is None:
        limite_recuperacao.falhou(_ip(request))
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Link inválido ou vencido. Peça um link novo em \"Esqueci minha senha\".")
    registro.usado_em = datetime.now()
    _mudar_senha(usuario, dados.senha_nova)
    limite_login.limpar(_ip(request))
    historico.registrar(db, TipoHistorico.CONFIGURACAO, "Senha redefinida pelo link do e-mail", usuario,
                        entidade="usuario", entidade_id=usuario.id)
    db.commit()
    return Mensagem(mensagem="Senha trocada. Entre com a senha nova.")


def _mudar_senha(usuario: Usuario, senha: str) -> None:
    usuario.senha_hash = gerar_hash(senha)
    usuario.senha_alterada_em = agora_utc()  # derruba as sessões abertas com a senha antiga


# --- Minha conta (C1) ---------------------------------------------------------------------


@router.get("/eu")
def eu(usuario: UsuarioAtual) -> UsuarioSaida:
    return UsuarioSaida.model_validate(usuario)


@router.post("/trocar-senha")
def trocar_senha(dados: TrocarSenha, usuario: UsuarioAtual, db: DbSession, token: Annotated[str, Depends(oauth2)]) -> Token:
    """C1, "trocar senha". Devolve um token novo: esta sessão continua e as outras caem."""
    if not senha_confere(dados.senha_atual, usuario.senha_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Senha atual incorreta")
    _mudar_senha(usuario, dados.senha_nova)
    db.execute(update(TokenSenha).where(TokenSenha.usuario_id == usuario.id, TokenSenha.usado_em.is_(None)).values(usado_em=datetime.now()))
    historico.registrar(db, TipoHistorico.CONFIGURACAO, "Senha trocada", usuario, entidade="usuario", entidade_id=usuario.id)
    db.commit()
    return Token(access_token=criar_token(usuario, token_manter(token)))


class Perfil(BaseModel):
    nome: Nome
    email: Email


@router.put("/eu")
def alterar_perfil(dados: Perfil, usuario: UsuarioAtual, db: DbSession) -> UsuarioSaida:
    """C1, "Sua conta": nome e e-mail (o e-mail também serve para entrar e recebe o link de senha)."""
    if db.scalar(select(Usuario.id).where(Usuario.email == dados.email, Usuario.id != usuario.id)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Este e-mail já é de outra conta")
    antes = {"nome": usuario.nome, "email": usuario.email}
    usuario.nome = dados.nome
    usuario.email = dados.email
    depois = {"nome": usuario.nome, "email": usuario.email}
    if antes != depois:
        historico.registrar(db, TipoHistorico.CONFIGURACAO, "Dados da conta alterados", usuario,
                            entidade="usuario", entidade_id=usuario.id, antes=antes, depois=depois)
    db.commit()
    return UsuarioSaida.model_validate(usuario)
