"""Etiqueta de peso da balança lida na venda rápida. Os códigos são de etiquetas reais da loja."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.servicos import balanca
from tests.test_produtos import cat, novo  # noqa: F401
from tests.test_vendas import entrada


def ler(auth: TestClient, codigo: str):
    return auth.get(f"/api/produtos/codigo/{codigo}")


def test_formato_da_etiqueta():
    assert balanca.ler("2221000021378") == (2210, 2137)  # produto 2210, R$ 21,37
    assert balanca.ler("2000800010016") == (8, 1001)
    for outro in ("2221000021379", "7891000100103", "221000021378", "22210000213780", "222100002137x", "", "２２２１００００２１３７８"):
        assert balanca.ler(outro) is None, outro


@pytest.mark.parametrize(("total", "preco", "peso"), [
    (1003, 2055, "0.488"), (2137, 2055, "1.040"), (1006, 890, "1.130"),  # iguais ao que o caixa anterior lançou
    (1000, 1450, "0.690"),  # 0,690 × 14,50 = 10,005: a balança imprime 10,00
    (5, 2055, "0.002"),
])
def test_peso_sai_do_preco(total: int, preco: int, peso: str):
    assert balanca.quantidade(total, preco, "KG") == Decimal(peso)


def test_peso_que_nao_da_para_calcular():
    assert balanca.quantidade(0, 2055, "KG") is None  # etiqueta zerada
    assert balanca.quantidade(1000, 0, "KG") is None  # produto sem preço
    assert balanca.quantidade(1, 21790, "KG") is None  # menos de 1 g
    assert balanca.quantidade(33980, 16990, "UN") == 2
    assert balanca.quantidade(17000, 16990, "UN") is None  # não se vende 1,0006 saco


def test_leitor_soma_o_peso_e_vende(auth: TestClient, cat: int):  # noqa: F811
    p = novo(auth, cat, nome="Premiatta frango", unidade_venda="KG", preco_venda=2055, codigo_balanca=2210)
    assert p["codigo_balanca"] == 2210
    entrada(auth, p["id"], 5)
    lidos = [ler(auth, c).json() for c in ("2221000010037", "2221000021378")]
    assert [(x["id"], x["quantidade"]) for x in lidos] == [(p["id"], 0.488), (p["id"], 1.04)]

    v = auth.post("/api/vendas", json={
        "itens": [{"produto_id": p["id"], "quantidade": 1.528}], "forma_pagamento": "PIX"}).json()
    assert v["total"] == 1003 + 2137
    assert auth.get(f"/api/produtos/{p['id']}").json()["estoque_atual"] == 3.472


def test_codigo_de_barras_cadastrado_vence_a_etiqueta(auth: TestClient, cat: int):  # noqa: F811
    novo(auth, cat, nome="Granel", unidade_venda="KG", preco_venda=2055, codigo_balanca=2210)
    outro = novo(auth, cat, nome="Pacote", codigo_barras="2221000021378")
    r = ler(auth, "2221000021378").json()
    assert (r["id"], r["quantidade"]) == (outro["id"], 1)
    assert ler(auth, "7890000000000").json()["detail"] == "Código 7890000000000 não cadastrado"


def test_etiqueta_recusada_explica_o_motivo(auth: TestClient, cat: int):  # noqa: F811
    r = ler(auth, "2221000021378")
    assert r.status_code == 404 and r.json()["detail"]["codigo_balanca"] == 2210

    saco = novo(auth, cat, nome="Saco 15 kg", unidade_venda="UN", preco_venda=2000, codigo_balanca=2210)
    r = ler(auth, "2221000021378")
    assert r.status_code == 422 and "R$ 21,37" in r.json()["detail"] and "R$ 20,00 / UN" in r.json()["detail"]

    auth.post(f"/api/produtos/{saco['id']}/desativar")
    assert ler(auth, "2221000021378").status_code == 404


def test_codigo_na_balanca_no_cadastro(auth: TestClient, cat: int):  # noqa: F811
    a = novo(auth, cat, nome="Primeiro", codigo_balanca=8)
    novo(auth, cat, nome="Sem balança")
    novo(auth, cat, nome="Sem balança também")  # vazio pode repetir
    base = {"nome": "Segundo", "categoria_id": cat, "preco_venda": 100}
    r = auth.post("/api/produtos", json=base | {"codigo_balanca": 8})
    assert r.status_code == 409
    assert r.json()["detail"] == {"mensagem": "Código na balança já usado por PRIMEIRO", "produto_id": a["id"], "campo": "codigo_balanca"}
    for ruim in (0, -1, 10000, "x"):
        assert auth.post("/api/produtos", json=base | {"codigo_balanca": ruim}).status_code == 422, ruim

    dados = {"nome": "Primeiro", "categoria_id": cat, "preco_venda": a["preco_venda"], "codigo_balanca": 9}
    assert auth.put(f"/api/produtos/{a['id']}", json=dados).json()["codigo_balanca"] == 9
    h = auth.get("/api/historico", params={"tipo": "ALTERACAO_PRODUTO"}).json()["itens"][0]
    assert h["descricao"] == "Produto alterado: PRIMEIRO"
    assert auth.put(f"/api/produtos/{a['id']}", json=dados | {"codigo_balanca": None}).json()["codigo_balanca"] is None
