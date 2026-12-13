import json
import urllib.error

import pytest
from fastapi.testclient import TestClient

from app.servicos import cep


def responde(monkeypatch, resposta):
    """O ViaCEP de mentira: os testes não usam a internet."""
    def _baixar(_: str) -> bytes:
        if isinstance(resposta, Exception):
            raise resposta
        return resposta if isinstance(resposta, bytes) else json.dumps(resposta).encode()
    monkeypatch.setattr(cep, "_baixar", _baixar)


def test_cep_preenche_o_endereco(auth: TestClient, monkeypatch):
    responde(monkeypatch, {"cep": "01001-000", "logradouro": "Praça da Sé", "bairro": "Sé", "localidade": "São Paulo", "uf": "SP"})
    r = auth.get("/api/config/cep/01001000")
    assert r.status_code == 200
    assert r.json() == {"rua": "Praça da Sé", "bairro": "Sé", "cidade": "São Paulo", "uf": "SP"}


def test_cep_da_cidade_inteira_vem_sem_rua(auth: TestClient, monkeypatch):
    responde(monkeypatch, {"logradouro": "", "bairro": "", "localidade": "Gaspar", "uf": "SC"})
    assert auth.get("/api/config/cep/89110000").json() == {"rua": "", "bairro": "", "cidade": "Gaspar", "uf": "SC"}


@pytest.mark.parametrize("erro", [True, "true"])
def test_cep_que_nao_existe(auth: TestClient, monkeypatch, erro):
    responde(monkeypatch, {"erro": erro})
    assert auth.get("/api/config/cep/99999999").status_code == 404


@pytest.mark.parametrize("falha", [urllib.error.URLError("sem rede"), TimeoutError(), b"<html>login do wi-fi</html>", b"[]", b"{}"])
def test_sem_resposta_pede_para_preencher_a_mao(auth: TestClient, monkeypatch, falha):
    responde(monkeypatch, falha)
    r = auth.get("/api/config/cep/89110000")
    assert r.status_code == 503 and "à mão" in r.json()["detail"]


def test_cep_invalido_e_sem_login(client: TestClient, auth: TestClient):
    assert auth.get("/api/config/cep/89110-000").status_code == 422
    auth.headers.pop("Authorization")
    assert client.get("/api/config/cep/89110000").status_code == 401
