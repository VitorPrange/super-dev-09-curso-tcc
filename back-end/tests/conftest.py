"""Testes rodam no pam_agro_test. Cada teste roda numa transação que é
desfeita no fim, então o banco de teste volta sempre ao estado da migração."""

import os
from argparse import Namespace
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

os.environ["SEFAZ_AGENDADOR"] = "0"  # sem busca automática na SEFAZ durante os testes

from app.config import BACKEND_DIR, get_settings  # noqa: E402
from app.database import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Usuario  # noqa: E402
from app.seguranca import gerar_hash, limite_login, limite_recuperacao  # noqa: E402


@pytest.fixture(scope="session")
def engine_teste() -> Iterator[Engine]:
    url = get_settings().database_url_test
    if not url:
        pytest.exit("DATABASE_URL_TEST vazio no .env", returncode=1)

    # Garante que o banco de teste está na última migração.
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.cmd_opts = Namespace(x=["db=test"])
    command.upgrade(cfg, "head")

    engine = create_engine(url)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine_teste: Engine) -> Iterator[Session]:
    with engine_teste.connect() as conexao:
        transacao = conexao.begin()
        # Os commits das rotas viram savepoints dentro da transação do teste.
        session = Session(
            bind=conexao,
            join_transaction_mode="create_savepoint",
            expire_on_commit=False,
        )
        # A loja nasce com o arredondamento ligado; os testes de preço contam os centavos sem arredondar
        # (quem testa o arredondamento liga de novo).
        session.execute(text("UPDATE configuracao SET arredondar_precos = 0"))
        try:
            yield session
        finally:
            session.close()
            transacao.rollback()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    limite_login.limpar()
    limite_recuperacao.limpar()
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


USUARIO_TESTE = "loja"
SENHA_TESTE = "senha-de-teste-123"


@pytest.fixture
def usuario(db: Session) -> Usuario:
    u = Usuario(usuario=USUARIO_TESTE, nome="Loja Teste", senha_hash=gerar_hash(SENHA_TESTE))
    db.add(u)
    db.flush()
    return u


@pytest.fixture
def auth(client: TestClient, usuario: Usuario) -> TestClient:
    """Cliente já logado: manda o token em todas as requisições."""
    r = client.post(
        "/api/auth/login", data={"username": USUARIO_TESTE, "password": SENHA_TESTE}
    )
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return client
