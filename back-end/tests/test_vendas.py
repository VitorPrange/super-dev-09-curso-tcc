"""Encontro 8: venda rápida, estorno, movimentações, ajuste, saída manual e C4."""

from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Configuracao, Lancamento, MovimentoEstoque, Produto
from tests.test_analise import catalogo  # noqa: F401


def entrada(auth: TestClient, produto: int, qtd: float) -> None:
    r = auth.post("/api/estoque/ajuste", json={"itens": [{"produto_id": produto, "contado": qtd}], "autorizado": True})
    assert r.status_code == 200, r.text


def test_leitor_por_codigo(auth: TestClient, catalogo):
    r = auth.get("/api/produtos/codigo/7891000100103")
    assert r.status_code == 200 and r.json()["id"] == catalogo["Ração"]
    r = auth.get("/api/produtos/codigo/7890000000000")
    assert r.status_code == 404 and r.json()["detail"] == "Código 7890000000000 não cadastrado"


def test_venda_baixa_estoque_e_lanca_receita(auth: TestClient, catalogo, db: Session):
    entrada(auth, catalogo["Ração"], 10)
    corpo = {"itens": [{"produto_id": catalogo["Ração"], "quantidade": 2}, {"produto_id": catalogo["Ração"], "quantidade": 1},
                       {"produto_id": catalogo["Milho"], "quantidade": 0.5}],
             "forma_pagamento": "PIX"}
    assert auth.post("/api/vendas", json=corpo).status_code == 409  # milho sem saldo
    assert db.get(Produto, catalogo["Ração"]).estoque_atual == 10  # nada gravado
    corpo["itens"].pop()
    r = auth.post("/api/vendas", json=corpo)
    assert r.status_code == 201, r.text
    v = r.json()
    assert v["total"] == 31200 and v["qtd_itens"] == 1 and v["itens"][0]["quantidade"] == 3
    db.expire_all()
    assert db.get(Produto, catalogo["Ração"]).estoque_atual == 7
    lanc = db.scalar(select(Lancamento).where(Lancamento.venda_id == v["id"]))
    assert (lanc.tipo, lanc.valor, lanc.forma_pagamento, lanc.origem) == ("RECEITA", 31200, "PIX", "VENDA")
    assert auth.get("/api/vendas").json()["total"] == 1

    r = auth.post(f"/api/vendas/{v['id']}/estornar", json={"motivo": "Cliente devolveu"})
    assert r.json()["estornada_em"]
    db.expire_all()
    assert db.get(Produto, catalogo["Ração"]).estoque_atual == 10
    estorno = db.scalar(select(Lancamento).where(Lancamento.estorno_de_id == lanc.id))
    assert estorno.tipo == "DESPESA" and estorno.valor == 31200
    assert auth.post(f"/api/vendas/{v['id']}/estornar", json={}).status_code == 409


def test_forma_de_pagamento_e_saldo_negativo(auth: TestClient, catalogo, db: Session):
    corpo = {"itens": [{"produto_id": catalogo["Farelo"], "quantidade": 1}]}
    assert auth.post("/api/vendas", json=corpo).status_code == 422  # pede forma (padrão)
    assert auth.post("/api/vendas", json=corpo | {"forma_pagamento": "BOLETO"}).status_code == 422
    cfg = auth.get("/api/config/estoque").json()
    auth.put("/api/config/estoque", json=cfg | {"pedir_forma_pagamento": False, "permitir_saldo_negativo": True})
    r = auth.post("/api/vendas", json=corpo | {"forma_pagamento": "PIX"})
    assert r.status_code == 201 and r.json()["forma_pagamento"] is None
    db.expire_all()
    assert db.get(Produto, catalogo["Farelo"]).estoque_atual == -1
    assert auth.get("/api/historico", params={"tipo": "CONFIGURACAO"}).json()["total"] == 1


def test_movimentacoes_ajuste_e_saida(auth: TestClient, catalogo, db: Session):
    entrada(auth, catalogo["Milho"], 5)
    r = auth.post("/api/estoque/ajuste", json={"itens": [{"produto_id": catalogo["Milho"], "contado": 5}], "autorizado": True})
    assert r.json()["movimentos"] == 0  # nada a ajustar
    r = auth.post("/api/estoque/ajuste", json={"itens": [{"produto_id": catalogo["Milho"], "contado": 3, "motivo": "Avaria"}], "autorizado": True})
    assert r.json()["itens"][0]["quantidade"] == -2
    assert auth.post("/api/estoque/saida", json={"itens": [{"produto_id": catalogo["Milho"], "quantidade": 4}]}).status_code == 409
    r = auth.post("/api/estoque/saida", json={"itens": [{"produto_id": catalogo["Milho"], "quantidade": 1, "motivo": "Perda"}]})
    assert r.json()["itens"][0]["tipo"] == "PERDA"
    db.expire_all()
    assert db.get(Produto, catalogo["Milho"]).estoque_atual == Decimal("2")

    m = auth.get("/api/estoque/movimentacoes", params={"produto_id": catalogo["Milho"]}).json()
    assert [x["tipo"] for x in m["itens"]] == ["PERDA", "AJUSTE", "AJUSTE"] and m["itens"][0]["usuario_nome"]
    m = auth.get("/api/estoque/movimentacoes", params={"tipo": ["AJUSTE"]}).json()
    assert m["total"] == 2
    assert auth.post("/api/estoque/ajuste", json={"itens": [{"produto_id": catalogo["Milho"], "contado": 1}], "autorizado": False}).status_code == 422


def test_entradas_e_saidas_do_produto(auth: TestClient, catalogo, db: Session):
    milho = catalogo["Milho"]
    entrada(auth, milho, 5)
    entrada(auth, milho, 3)  # ajuste para baixo: conta como saída
    entrada(auth, catalogo["Farelo"], 9)  # outro produto não entra na conta
    auth.post("/api/estoque/saida", json={"itens": [{"produto_id": milho, "quantidade": 1, "motivo": "Perda"}]})
    antiga = db.scalar(select(MovimentoEstoque).where(MovimentoEstoque.produto_id == milho).order_by(MovimentoEstoque.id))
    antiga.em = datetime.now() - timedelta(days=60)
    db.flush()

    url = "/api/estoque/movimentacoes"
    qtds = lambda **p: [m["quantidade"] for m in auth.get(url, params={"produto_id": milho} | p).json()["itens"]]  # noqa: E731
    assert qtds() == [-1, -2, 5]
    assert qtds(sentido="ENTRADA") == [5]
    assert qtds(sentido="SAIDA") == [-1, -2]
    desde = (date.today() - timedelta(days=30)).isoformat()
    assert qtds(de=desde) == [-1, -2]
    assert auth.get(url, params={"sentido": "X"}).status_code == 422

    assert auth.get(f"{url}/totais", params={"produto_id": milho}).json() == {
        "entradas": 5, "saidas": 3, "qtd_entradas": 1, "qtd_saidas": 2}
    assert auth.get(f"{url}/totais", params={"produto_id": milho, "de": desde}).json() == {
        "entradas": 0, "saidas": 3, "qtd_entradas": 0, "qtd_saidas": 2}
    planilha = auth.get(f"{url}/exportar", params={"produto_id": milho, "sentido": "ENTRADA"}).text
    assert len(planilha.strip().splitlines()) == 2  # cabeçalho + a entrada


def test_config_estoque(auth: TestClient, db: Session):
    c = auth.get("/api/config/estoque").json()
    assert c == {"modo_entrada_estoque": "POR_ITEM", "permitir_saldo_negativo": False, "pedir_forma_pagamento": True, "estoque_minimo_padrao": 0.0, "quantidade_inteira": False, "documento_venda": "NFCE"}
    assert auth.put("/api/config/estoque", json=c | {"modo_entrada_estoque": "X"}).status_code == 422
    auth.put("/api/config/estoque", json=c | {"modo_entrada_estoque": "MANUAL", "estoque_minimo_padrao": 2})
    db.expire_all()
    assert db.get(Configuracao, 1).modo_entrada_estoque == "MANUAL"


def test_documento_da_venda(auth: TestClient, catalogo):
    """Cada venda guarda o tipo que estava escolhido; trocar depois não muda as antigas."""
    entrada(auth, catalogo["Ração"], 10)
    corpo = {"itens": [{"produto_id": catalogo["Ração"], "quantidade": 1}], "forma_pagamento": "PIX"}
    cupom = auth.post("/api/vendas", json=corpo).json()
    assert cupom["documento"] == "NFCE"  # padrão
    c = auth.get("/api/config/estoque").json()
    assert auth.put("/api/config/estoque", json=c | {"documento_venda": "PRE_VENDA"}).status_code == 422
    assert auth.put("/api/config/estoque", json=c | {"documento_venda": "NFE"}).json()["documento_venda"] == "NFE"
    assert auth.post("/api/vendas", json=corpo).json()["documento"] == "NFE"
    assert auth.post("/api/vendas/so-valor", json={"valor": 500, "forma_pagamento": "PIX"}).json()["documento"] == "NFE"
    assert auth.get(f"/api/vendas/{cupom['id']}").json()["documento"] == "NFCE"


def test_quantidade_so_inteira(auth: TestClient, catalogo, db: Session):
    entrada(auth, catalogo["Ração"], 10)
    c = auth.get("/api/config/estoque").json()
    assert auth.put("/api/config/estoque", json=c | {"quantidade_inteira": True}).json()["quantidade_inteira"] is True
    venda = {"itens": [{"produto_id": catalogo["Ração"], "quantidade": 1.5}], "forma_pagamento": "PIX"}
    r = auth.post("/api/vendas", json=venda)
    assert r.status_code == 422 and "só aceita número inteiro" in r.json()["detail"]
    saida = {"itens": [{"produto_id": catalogo["Ração"], "quantidade": 0.5}]}
    assert auth.post("/api/estoque/saida", json=saida).status_code == 422
    ajuste = {"itens": [{"produto_id": catalogo["Ração"], "contado": 9.5}], "autorizado": True}
    assert auth.post("/api/estoque/ajuste", json=ajuste).status_code == 422
    venda["itens"][0]["quantidade"] = 2
    assert auth.post("/api/vendas", json=venda).status_code == 201

    # Produto a granel (kg) continua aceitando decimais.
    db.get(Produto, catalogo["Ração"]).unidade_venda = "KG"
    db.flush()
    venda["itens"][0]["quantidade"] = 1.5
    assert auth.post("/api/vendas", json=venda).status_code == 201


def test_historico_mostra_cliente_e_busca_por_nome(auth: TestClient, catalogo):
    entrada(auth, catalogo["Ração"], 10)
    r = auth.post("/api/vendas", json={"itens": [{"produto_id": catalogo["Ração"], "quantidade": 2}],
                                       "forma_pagamento": "CREDITO", "parcelas": 3, "observacao": "Seu Luiz"})
    assert r.status_code == 201, r.text
    v = r.json()
    assert v["parcelas"] == 3
    registros = auth.get("/api/historico", params={"q": "luiz"}).json()["itens"]
    assert len(registros) == 1
    texto = registros[0]["descricao"]
    assert texto.startswith(f"Venda nº {v['id']} — Seu Luiz — 1 item — R$ ") and texto.endswith("(Crédito em 3x)")
    assert registros[0]["depois"]["itens"][0].startswith("RAÇÃO")
    # Busca também pelo produto vendido.
    assert auth.get("/api/historico", params={"q": "ração", "tipo": "VENDA"}).json()["total"] == 1

    auth.post(f"/api/vendas/{v['id']}/estornar", json={})
    estorno = auth.get("/api/historico", params={"q": "estorno"}).json()["itens"][0]
    assert estorno["descricao"].startswith(f"Estorno da venda nº {v['id']} — Seu Luiz")


def test_parcelas_so_no_credito(auth: TestClient, catalogo):
    entrada(auth, catalogo["Ração"], 10)
    r = auth.post("/api/vendas", json={"itens": [{"produto_id": catalogo["Ração"], "quantidade": 1}],
                                       "forma_pagamento": "PIX", "parcelas": 3})
    assert r.json()["parcelas"] is None


def test_venda_so_com_valor(auth: TestClient, catalogo, db: Session):
    r = auth.post("/api/vendas/so-valor", json={"valor": 20000, "forma_pagamento": "DINHEIRO", "observacao": "Fiado do seu Luiz"})
    assert r.status_code == 201, r.text
    v = r.json()
    assert v["total"] == 20000 and v["itens"] == []
    assert auth.get("/api/vendas").json()["total"] == 1
    lanc = db.scalar(select(Lancamento).where(Lancamento.venda_id == v["id"]))
    assert (lanc.tipo, lanc.valor) == ("RECEITA", 20000)
    h = auth.get("/api/historico", params={"q": "fiado"}).json()["itens"][0]
    assert h["descricao"] == f"Venda nº {v['id']} só com valor — Fiado do seu Luiz — R$ 200,00 (Dinheiro)"
    assert auth.post("/api/vendas/so-valor", json={"valor": 0, "forma_pagamento": "PIX"}).status_code == 422
    assert auth.post(f"/api/vendas/{v['id']}/estornar", json={}).status_code == 200
