"""Configurações > Testes > Limpar: some tudo, menos as contas."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Categoria, Configuracao, EstadoSefaz
from app.servicos import backup, limpeza

VENDIDO = "7891000100103"


@pytest.fixture
def com_dados(auth: TestClient, db: Session) -> TestClient:
    categoria = Categoria(nome="PET")
    db.add_all([categoria, EstadoSefaz(id=1, ult_nsu="000000000000123", certificado_titular="LOJA", ultimos_documentos=2)])
    db.flush()
    produto = auth.post("/api/produtos", json={
        "nome": "Areia", "categoria_id": categoria.id, "preco_venda": 1000, "codigo_barras": VENDIDO, "estoque_inicial": 5,
        "preco_travado": True, "margem_individual": 20}).json()
    r = auth.post("/api/vendas", json={"itens": [{"produto_id": produto["id"], "quantidade": 1}], "forma_pagamento": "PIX"})
    assert r.status_code == 201, r.text
    auth.put("/api/config/loja", json={"nome_loja": "Minha loja"})
    return auth


def test_apaga_tudo_menos_as_contas(com_dados: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch):
    # O ALTER TABLE confirmaria a transação do teste.
    chamadas = []
    monkeypatch.setattr(limpeza, "zerar_numeracao", lambda _: chamadas.append("numeração"))
    monkeypatch.setattr(backup, "criar", lambda motivo: chamadas.append(motivo) or Path("copia.sql.gz"))
    senha_antes = db.execute(select(Base.metadata.tables["usuario"].c.senha_hash)).scalars().all()

    r = com_dados.post("/api/sistema/limpar")
    assert r.status_code == 200 and r.json() == {"backup": "copia.sql.gz"}
    assert chamadas == ["antes-de-limpar", "numeração"]

    restantes = {t.name: n for t in Base.metadata.sorted_tables if (n := db.scalar(select(func.count()).select_from(t)))}
    assert restantes == {"usuario": 1, "configuracao": 1, "estado_sefaz": 1}
    assert db.execute(select(Base.metadata.tables["usuario"].c.senha_hash)).scalars().all() == senha_antes
    config = db.get(Configuracao, 1)
    assert (config.nome_loja, config.margem_global, config.arredondar_precos) == ("", 30, True)
    sefaz = db.get(EstadoSefaz, 1)
    assert (sefaz.certificado_titular, sefaz.ult_nsu) == ("LOJA", "0" * 15)
    assert com_dados.get("/api/auth/eu").status_code == 200  # continua conectado
    assert com_dados.get("/api/inicio").status_code == 200


def test_sem_backup_nao_apaga(com_dados: TestClient, monkeypatch: pytest.MonkeyPatch):
    def falhar(_: str):
        raise backup.ErroBackup("Disco cheio.")

    monkeypatch.setattr(backup, "criar", falhar)
    r = com_dados.post("/api/sistema/limpar")
    assert r.status_code == 503 and "Nada foi apagado" in r.json()["detail"]
    assert com_dados.get("/api/produtos").json()["total"] == 1


def test_pede_login(client: TestClient):
    assert client.post("/api/sistema/limpar").status_code == 401
