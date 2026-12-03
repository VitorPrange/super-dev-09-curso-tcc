"""X1 login, cadastro do usuário único (primeiro acesso) e "Esqueci minha senha".

Um usuário só (D13): o cadastro pela tela só funciona enquanto não existe nenhum. Sem servidor de
e-mail, a recuperação usa um código mostrado uma vez no cadastro (ver `seguranca.gerar_codigo_recuperacao`).
"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, StringConstraints
from sqlalchemy import func, or_, select

from app.database import DbSession
from app.models import Configuracao, Usuario
from app.models.enums import TipoHistorico
from app.schemas import Token, TrocarSenha, UsuarioSaida
from app.schemas.comum import Cnpj
from app.seguranca import (
    UsuarioAtual, criar_token, gerar_codigo_recuperacao, gerar_hash, limite_login, limite_recuperacao,
    normalizar_codigo, senha_confere,
)
from app.servicos import historico

router = APIRouter(prefix="/api/auth", tags=["login"])

Senha = Annotated[str, StringConstraints(min_length=8, max_length=128)]
Email = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120, pattern=r"^$|^[^@\s]+@[^@\s]+\.[^@\s]+$")]


def _ip(request: Request) -> str:
    return request.client.host if request.client else "?"


def _por_login(db: DbSession, login: str) -> Usuario | None:
    login = login.strip()
    return db.scalar(select(Usuario).where(or_(Usuario.usuario == login, Usuario.email == login)))


@router.post("/login")
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession, request: Request) -> Token:
    """X1. Recebe `username` e `password` como formulário (padrão OAuth2)."""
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
    return Token(access_token=criar_token(usuario))


# --- Cadastro (primeiro acesso) ----------------------------------------------------------


class Situacao(BaseModel):
    tem_usuario: bool


@router.get("/situacao")
def situacao(db: DbSession) -> Situacao:
    """Sem login. A tela de entrada usa para mandar ao cadastro quando o sistema é novo."""
    return Situacao(tem_usuario=(db.scalar(select(func.count(Usuario.id))) or 0) > 0)


class Cadastro(BaseModel):
    usuario: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=60, pattern=r"^[A-Za-z0-9._-]+$")]
    nome: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    email: Email | None = None
    senha: Senha
    nome_loja: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    cnpj_loja: Cnpj | None = None


class CadastroFeito(Token):
    codigo_recuperacao: str


@router.post("/cadastro", status_code=status.HTTP_201_CREATED)
def cadastrar(dados: Cadastro, db: DbSession) -> CadastroFeito:
    """X2. Cria o usuário único e já devolve o token (entra direto). Recusa se já houver usuário."""
    if db.scalar(select(func.count(Usuario.id))):
        raise HTTPException(status.HTTP_409_CONFLICT, "O PAM já tem um usuário. Entre com ele ou use \"Esqueci minha senha\".")
    codigo = gerar_codigo_recuperacao()
    usuario = Usuario(
        usuario=dados.usuario, nome=dados.nome, email=dados.email or None,
        senha_hash=gerar_hash(dados.senha), codigo_recuperacao_hash=gerar_hash(codigo),
        ultimo_acesso=datetime.now(),
    )
    db.add(usuario)
    config = db.get(Configuracao, 1)
    assert config is not None
    config.nome_loja = dados.nome_loja
    config.cnpj_loja = dados.cnpj_loja
    db.flush()
    historico.registrar(db, TipoHistorico.CONFIGURACAO, f"Primeiro acesso: usuário {dados.usuario} e loja {dados.nome_loja} cadastrados",
                        usuario, entidade="usuario", entidade_id=usuario.id)
    db.commit()
    return CadastroFeito(access_token=criar_token(usuario), codigo_recuperacao=codigo)


# --- Esqueci minha senha ------------------------------------------------------------------


class Recuperar(BaseModel):
    usuario: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    codigo: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    senha_nova: Senha


class CodigoNovo(BaseModel):
    codigo_recuperacao: str


@router.post("/recuperar")
def recuperar(dados: Recuperar, db: DbSession, request: Request) -> CodigoNovo:
    """Troca a senha com o código de recuperação. O código usado deixa de valer e volta um novo."""
    limite_recuperacao.conferir(_ip(request))
    usuario = _por_login(db, dados.usuario)
    codigo_hash = usuario.codigo_recuperacao_hash if usuario else None
    if not senha_confere(normalizar_codigo(dados.codigo), codigo_hash):
        limite_recuperacao.falhou(_ip(request))
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Usuário ou código de recuperação incorretos")
    assert usuario is not None
    limite_recuperacao.limpar(_ip(request))
    limite_login.limpar(_ip(request))
    novo = gerar_codigo_recuperacao()
    usuario.senha_hash = gerar_hash(dados.senha_nova)
    usuario.codigo_recuperacao_hash = gerar_hash(novo)
    historico.registrar(db, TipoHistorico.CONFIGURACAO, "Senha redefinida pelo código de recuperação", usuario,
                        entidade="usuario", entidade_id=usuario.id)
    db.commit()
    return CodigoNovo(codigo_recuperacao=novo)


class ConfirmarSenha(BaseModel):
    senha_atual: str


@router.post("/codigo-recuperacao")
def novo_codigo(dados: ConfirmarSenha, usuario: UsuarioAtual, db: DbSession) -> CodigoNovo:
    """C1: gera outro código (o anterior deixa de valer). Pede a senha atual."""
    if not senha_confere(dados.senha_atual, usuario.senha_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Senha atual incorreta")
    novo = gerar_codigo_recuperacao()
    usuario.codigo_recuperacao_hash = gerar_hash(novo)
    historico.registrar(db, TipoHistorico.CONFIGURACAO, "Novo código de recuperação gerado", usuario,
                        entidade="usuario", entidade_id=usuario.id)
    db.commit()
    return CodigoNovo(codigo_recuperacao=novo)


# --- Conta (C1) ---------------------------------------------------------------------------


class Eu(UsuarioSaida):
    tem_codigo_recuperacao: bool


@router.get("/eu")
def eu(usuario: UsuarioAtual) -> Eu:
    return Eu(**UsuarioSaida.model_validate(usuario).model_dump(), tem_codigo_recuperacao=usuario.codigo_recuperacao_hash is not None)


@router.post("/trocar-senha", status_code=status.HTTP_204_NO_CONTENT)
def trocar_senha(dados: TrocarSenha, usuario: UsuarioAtual, db: DbSession) -> None:
    """C1, "trocar senha"."""
    if not senha_confere(dados.senha_atual, usuario.senha_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Senha atual incorreta")
    usuario.senha_hash = gerar_hash(dados.senha_nova)
    historico.registrar(db, TipoHistorico.CONFIGURACAO, "Senha trocada", usuario, entidade="usuario", entidade_id=usuario.id)
    db.commit()


class Perfil(BaseModel):
    nome: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    email: Email | None = None


@router.put("/eu")
def alterar_perfil(dados: Perfil, usuario: UsuarioAtual, db: DbSession) -> Eu:
    """C1, "Sua conta": nome e e-mail (o e-mail também serve para entrar)."""
    email = dados.email or None
    if email and db.scalar(select(Usuario.id).where(Usuario.email == email, Usuario.id != usuario.id)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "E-mail já usado")
    antes = {"nome": usuario.nome, "email": usuario.email}
    usuario.nome = dados.nome
    usuario.email = email
    depois = {"nome": usuario.nome, "email": usuario.email}
    if antes != depois:
        historico.registrar(db, TipoHistorico.CONFIGURACAO, "Dados da conta alterados", usuario,
                            entidade="usuario", entidade_id=usuario.id, antes=antes, depois=depois)
    db.commit()
    return eu(usuario)
