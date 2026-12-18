"""O que muda no programa instalado: telas no mesmo endereço da API e .env só do Pet Agro."""

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import config
from app.main import servir_telas


@pytest.fixture
def site(tmp_path: Path) -> TestClient:
    (tmp_path / "index.html").write_text("<html>PAM</html>", encoding="utf-8")
    (tmp_path / "main-ABC.js").write_text("ok", encoding="utf-8")
    api = FastAPI()

    @api.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    servir_telas(api, tmp_path)
    return TestClient(api)


PAGINA = {"accept": "text/html,application/xhtml+xml"}


@pytest.mark.parametrize("rota", ["/", "/inicio", "/redefinir-senha?token=abc", "/notas/12"])
def test_rotas_do_angular_abrem_a_pagina(site: TestClient, rota: str):
    r = site.get(rota, headers=PAGINA)
    assert r.status_code == 200 and "PAM" in r.text
    assert r.headers["cache-control"] == "no-cache"


def test_api_e_arquivos(site: TestClient):
    assert site.get("/api/health").json() == {"status": "ok"}
    assert site.get("/main-ABC.js").text == "ok"
    assert site.get("/main-VELHO.js").status_code == 404
    for metodo in ("GET", "POST"):
        assert site.request(metodo, "/api/nao-existe", headers=PAGINA).status_code == 404


def test_instalado_ignora_variavel_de_outro_programa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    env = tmp_path / ".env"
    env.write_text("DATABASE_URL=mysql+pymysql://do-pam\n", encoding="utf-8")
    monkeypatch.setenv("DATABASE_URL", "postgres://outro-programa")
    monkeypatch.setattr(config, "INSTALADO", True)
    assert config.Settings(_env_file=env).database_url == "mysql+pymysql://do-pam"
    monkeypatch.setattr(config, "INSTALADO", False)
    assert config.Settings(_env_file=env).database_url == "postgres://outro-programa"
