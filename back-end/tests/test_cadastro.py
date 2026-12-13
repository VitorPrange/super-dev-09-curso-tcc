"""Criar conta, "Esqueci minha senha" (link por e-mail), sessões, dados da loja e avisos (C6)."""

import re
import time
from datetime import datetime, timedelta
from email.parser import BytesParser
from email.policy import default

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from tests.conftest import SENHA_TESTE

CADASTRO = {"usuario": "mae", "nome": "Maria", "email": "Maria@Exemplo.com", "senha": "senha-forte-1"}


@pytest.fixture
def caixa(tmp_path, monkeypatch):
    """Sem SMTP nos testes: os e-mails viram arquivos .eml nesta pasta."""
    from app.servicos import email

    monkeypatch.setattr(email, "PASTA_SAIDA", tmp_path)
    return tmp_path


def link_do_email(caixa) -> str:
    (eml,) = sorted(caixa.glob("*.eml"))[-1:]
    corpo = BytesParser(policy=default).parsebytes(eml.read_bytes()).get_content()
    return re.search(r"token=([\w-]+)", corpo).group(1)


def test_criar_conta_sempre_disponivel(client: TestClient, usuario):
    # Já existe uma conta (fixture `usuario`) e mesmo assim dá para criar outra: sistema comum.
    r = client.post("/api/auth/cadastro", json=CADASTRO)
    assert r.status_code == 201, r.text
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    eu = client.get("/api/auth/eu").json()
    assert eu["usuario"] == "mae" and eu["email"] == "maria@exemplo.com"  # e-mail guardado em minúsculas

    assert client.post("/api/auth/cadastro", json=CADASTRO | {"email": "outro@exemplo.com"}).status_code == 409  # usuário repetido
    assert client.post("/api/auth/cadastro", json=CADASTRO | {"usuario": "outra"}).status_code == 409  # e-mail repetido
    assert client.post("/api/auth/login", data={"username": "MARIA@exemplo.com", "password": "senha-forte-1"}).status_code == 200


def test_cadastro_valida_campos(client: TestClient):
    assert client.post("/api/auth/cadastro", json=CADASTRO | {"senha": "curta"}).status_code == 422
    assert client.post("/api/auth/cadastro", json=CADASTRO | {"usuario": "com espaço"}).status_code == 422
    assert client.post("/api/auth/cadastro", json=CADASTRO | {"email": "sem-arroba"}).status_code == 422
    sem_email = {k: v for k, v in CADASTRO.items() if k != "email"}
    assert client.post("/api/auth/cadastro", json=sem_email).status_code == 422


def test_esqueci_a_senha_por_email(client: TestClient, caixa):
    client.post("/api/auth/cadastro", json=CADASTRO)
    client.headers.pop("Authorization", None)

    # Mesma resposta para e-mail que existe e que não existe (não revela quem tem conta).
    nao = client.post("/api/auth/esqueci-senha", json={"email": "ninguem@exemplo.com"})
    sim = client.post("/api/auth/esqueci-senha", json={"email": "maria@exemplo.com"})
    assert nao.status_code == sim.status_code == 200 and nao.json() == sim.json()
    assert len(list(caixa.glob("*.eml"))) == 1

    token = link_do_email(caixa)
    assert client.get("/api/auth/redefinir-senha", params={"token": token}).json() == {"valido": True, "usuario": "mae"}
    assert client.post("/api/auth/redefinir-senha", json={"token": token, "senha_nova": "nova-senha-123"}).status_code == 200

    assert client.post("/api/auth/login", data={"username": "mae", "password": "senha-forte-1"}).status_code == 401
    assert client.post("/api/auth/login", data={"username": "mae", "password": "nova-senha-123"}).status_code == 200
    # O link vale uma vez só.
    assert client.get("/api/auth/redefinir-senha", params={"token": token}).json()["valido"] is False
    assert client.post("/api/auth/redefinir-senha", json={"token": token, "senha_nova": "outra-senha-123"}).status_code == 400


def test_link_novo_invalida_o_anterior_e_vence(client: TestClient, caixa, db):
    from app.models import TokenSenha

    client.post("/api/auth/cadastro", json=CADASTRO)
    client.post("/api/auth/esqueci-senha", json={"email": "maria@exemplo.com"})
    primeiro = link_do_email(caixa)
    client.post("/api/auth/esqueci-senha", json={"email": "maria@exemplo.com"})
    segundo = link_do_email(caixa)
    assert primeiro != segundo
    assert client.get("/api/auth/redefinir-senha", params={"token": primeiro}).json()["valido"] is False

    for t in db.scalars(select(TokenSenha)):
        t.expira_em = datetime.now() - timedelta(minutes=1)
    db.flush()
    assert client.get("/api/auth/redefinir-senha", params={"token": segundo}).json()["valido"] is False


def test_pedidos_de_link_sao_limitados(client: TestClient, caixa):
    codigos = [client.post("/api/auth/esqueci-senha", json={"email": "x@exemplo.com"}).status_code for _ in range(6)]
    assert codigos == [200] * 5 + [429]


def test_trocar_senha_derruba_outras_sessoes(auth: TestClient):
    antigo = auth.headers["Authorization"]
    time.sleep(1.1)  # o token guarda o horário em segundos
    r = auth.post("/api/auth/trocar-senha", json={"senha_atual": SENHA_TESTE, "senha_nova": "nova-senha-123"})
    assert r.status_code == 200
    novo = f"Bearer {r.json()['access_token']}"
    assert auth.get("/api/auth/eu", headers={"Authorization": novo}).status_code == 200
    assert auth.get("/api/auth/eu", headers={"Authorization": antigo}).status_code == 401


def test_loja_endereco_e_historico(auth: TestClient):
    endereco = {"cep_loja": "89110000", "rua_loja": "Rua A", "numero_loja": "S/N", "complemento_loja": "sala 2",
                "bairro_loja": "Centro", "cidade_loja": "Gaspar", "uf_loja": "SC"}
    loja = auth.put("/api/config/loja", json={"nome_loja": "Loja"} | endereco).json()
    assert {c: loja[c] for c in endereco} == endereco
    assert auth.put("/api/config/loja", json={"nome_loja": "Loja", "cep_loja": "89110-000"}).status_code == 422
    assert any(h["descricao"] == "Dados da loja alterados" for h in auth.get("/api/historico").json()["itens"])


def test_preferencias_de_avisos(auth: TestClient):
    prefs = auth.get("/api/config/notificacoes").json()["avisos"]
    assert all(p["ligado"] for p in prefs)
    assert auth.put("/api/config/notificacoes", json={"desligados": ["INVENTADO"]}).status_code == 422
    r = auth.put("/api/config/notificacoes", json={"desligados": ["ESTOQUE_BAIXO"]}).json()
    assert [p["tipo"] for p in r["avisos"] if not p["ligado"]] == ["ESTOQUE_BAIXO"]

    pid = auth.post("/api/produtos", json={"nome": "Ração", "preco_venda": 1000, "estoque_minimo": 5}).json()
    assert pid
    assert "ESTOQUE_BAIXO" not in {a["tipo"] for a in auth.get("/api/avisos").json()["itens"]}


def test_margem_conta_como_passo(auth: TestClient):
    auth.put("/api/config/precos", json={"margem_global": "35", "arredondar_precos": False})
    assert auth.get("/api/inicio").json()["passos"]["margem"] is True


def test_manter_conectado_da_30_dias(client):
    import jwt as pyjwt

    client.post("/api/auth/cadastro", json={"nome": "Ana", "usuario": "ana30", "email": "ana30@exemplo.com", "senha": "senha-forte-1"})

    def validade(manter: bool) -> tuple[float, str]:
        r = client.post("/api/auth/login", data={"username": "ana30", "password": "senha-forte-1", "manter": manter})
        token = r.json()["access_token"]
        dados = pyjwt.decode(token, options={"verify_signature": False})
        return (dados["exp"] - dados["iat"]) / 3600, token

    horas, _ = validade(False)
    assert horas == 8
    horas, token = validade(True)
    assert horas == 30 * 24
    # Trocar a senha renova o token sem perder o "Manter conectado".
    r = client.post("/api/auth/trocar-senha", json={"senha_atual": "senha-forte-1", "senha_nova": "senha-forte-2"},
                    headers={"Authorization": f"Bearer {token}"})
    novo = pyjwt.decode(r.json()["access_token"], options={"verify_signature": False})
    assert (novo["exp"] - novo["iat"]) / 3600 == 30 * 24
