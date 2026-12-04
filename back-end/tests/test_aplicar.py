"""Encontro 6: etapa 3 (escolhas, rascunho, parcelas), aplicar em uma transação e rejeitar."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Configuracao, MovimentoEstoque, Nota, Parcela, PrecoHistorico, Produto, Vinculo
from app.models.enums import ModoEntradaEstoque
from app.servicos import estoque
from tests.test_analise import catalogo, importar  # noqa: F401  (fixture e helper)


def decisao(auth: TestClient, nota: int) -> dict:
    r = auth.get(f"/api/notas/{nota}/decisao")
    assert r.status_code == 200, r.text
    return r.json()


def escolher(auth: TestClient, nota: int, item: int, **corpo) -> dict:
    r = auth.put(f"/api/notas/{nota}/itens/{item}/escolha", json=corpo)
    assert r.status_code == 200, r.text
    return r.json()


def test_item_novo_pede_categoria_e_cadastra(auth: TestClient, catalogo, db: Session):
    nota = importar(auth, 0)  # 1 item novo, custo 20,00
    d = decisao(auth, nota)
    item = d["itens"][0]
    assert item["decisao"] == "CADASTRAR" and item["pendencia"].startswith("Escolha a categoria")
    assert d["selecao"]["pode_aplicar"] is False
    assert auth.post(f"/api/notas/{nota}/aplicar", json={"autorizado": True}).status_code == 409

    d = escolher(auth, nota, item["item_id"], cadastro={"categoria_id": catalogo["categoria"], "nome": "Sal mineral"})
    assert d["selecao"] == d["selecao"] | {"cadastros": 1, "pendencias": [], "pode_aplicar": True}
    assert d["itens"][0]["entrada"] == d["itens"][0]["quantidade_estoque"]

    r = auth.post(f"/api/notas/{nota}/aplicar", json={"autorizado": True})
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "APLICADA"

    p = db.scalar(select(Produto).where(Produto.nome == "Sal mineral"))
    assert p is not None and p.preco_venda == 2600 and p.ultimo_custo == Decimal("20")
    assert p.estoque_atual > 0
    assert db.scalar(select(Vinculo).where(Vinculo.produto_id == p.id)) is not None
    h = db.scalar(select(PrecoHistorico).where(PrecoHistorico.produto_id == p.id, PrecoHistorico.nota_id == nota))
    assert h is not None and h.origem == "NOTA"
    assert all(pa.situacao == "ABERTA" for pa in db.get(Nota, nota).parcelas)
    # Aplicada não volta para a revisão.
    assert auth.get(f"/api/notas/{nota}/decisao").status_code == 409


def test_aumento_atualiza_e_reducao_pede_confirmacao(auth: TestClient, catalogo, db: Session):
    nota = importar(auth, 1)
    racao, farelo = decisao(auth, nota)["itens"]
    assert racao["decisao"] == "ATUALIZAR"
    # Preço manual menor que o atual vira redução: pede confirmação.
    auth.patch(f"/api/notas/{nota}/itens/{racao['item_id']}/preco", json={"acao": "MANUAL", "preco": 9900})
    d = decisao(auth, nota)
    assert d["itens"][0]["decisao"] == "MANTER" and d["selecao"]["reducoes"] == 0  # redução começa mantida
    d = escolher(auth, nota, racao["item_id"], decisao="ATUALIZAR")
    assert d["selecao"]["reducoes"] == 1 and d["selecao"]["pendencias"] == ["Confirme a redução de preço de Ração bovina 25 kg"]
    escolher(auth, nota, racao["item_id"], reducao_confirmada=True)
    escolher(auth, nota, farelo["item_id"], decisao="MANTER")
    d = decisao(auth, nota)
    assert d["selecao"]["pendencias"] == [] and d["selecao"]["precos"] == 1

    assert auth.post(f"/api/notas/{nota}/aplicar", json={"autorizado": True}).status_code == 200
    assert db.get(Produto, catalogo["Ração"]).preco_venda == 9900
    assert db.get(Produto, catalogo["Farelo"]).preco_venda == 5200  # manteve
    # Ração casou pelo EAN: o vínculo é criado para a próxima nota.
    assert db.scalar(select(Vinculo).where(Vinculo.produto_id == catalogo["Ração"])) is not None


def test_vincular_a_existente_com_fator(auth: TestClient, catalogo, db: Session):
    nota = importar(auth, 0)
    item = decisao(auth, nota)["itens"][0]
    d = escolher(auth, nota, item["item_id"], decisao="VINCULAR", vincular_produto_id=catalogo["Milho"], fator=2)
    i = d["itens"][0]
    assert i["produto"]["id"] == catalogo["Milho"] and i["casado_por"] == "ESCOLHA"
    assert i["custo_unitario"] == 10.0 and i["quantidade_estoque"] == item["q_com"] * 2
    assert d["selecao"]["vinculos"] == 1 and d["selecao"]["precos"] == 0
    auth.post(f"/api/notas/{nota}/aplicar", json={"autorizado": True})
    v = db.scalar(select(Vinculo).where(Vinculo.produto_id == catalogo["Milho"]))
    assert v.fator_conversao == Decimal("2")
    assert db.get(Produto, catalogo["Milho"]).preco_venda == 7800


def test_escolhas_invalidas(auth: TestClient, catalogo):
    nota = importar(auth, 1)
    item = decisao(auth, nota)["itens"][0]["item_id"]
    url = f"/api/notas/{nota}/itens/{item}/escolha"
    assert auth.put(url, json={"decisao": "CADASTRAR"}).status_code == 422  # já cadastrado
    nota0 = importar(auth, 0)
    novo = decisao(auth, nota0)["itens"][0]["item_id"]
    url = f"/api/notas/{nota0}/itens/{novo}/escolha"
    assert auth.put(url, json={"decisao": "ATUALIZAR"}).status_code == 422
    assert auth.put(url, json={"vincular_produto_id": 999999}).status_code == 422
    assert auth.put(url, json={"fator": 0}).status_code == 422
    assert auth.put(url, json={"cadastro": {"codigo_barras": "7891000100103"}}).status_code == 409


def test_nao_cadastrar_e_modo_de_estoque(auth: TestClient, catalogo, db: Session):
    db.get(Configuracao, 1).modo_entrada_estoque = ModoEntradaEstoque.MANUAL
    db.flush()
    nota = importar(auth, 1)
    racao, farelo = decisao(auth, nota)["itens"]
    assert racao["entrada"] is None
    db.get(Configuracao, 1).modo_entrada_estoque = ModoEntradaEstoque.POR_ITEM
    db.flush()
    d = escolher(auth, nota, farelo["item_id"], estoque={"entrar": False})
    assert d["itens"][1]["entrada"] is None and d["itens"][0]["entrada"] == racao["quantidade_estoque"]
    d = escolher(auth, nota, racao["item_id"], estoque={"quantidade": 3})
    assert d["itens"][0]["entrada"] == 3
    auth.post(f"/api/notas/{nota}/aplicar", json={"autorizado": True})
    assert db.get(Produto, catalogo["Ração"]).estoque_atual == Decimal("3")
    assert db.get(Produto, catalogo["Farelo"]).estoque_atual == 0

    nota0 = importar(auth, 0)
    item = decisao(auth, nota0)["itens"][0]["item_id"]
    d = escolher(auth, nota0, item, decisao="NAO_CADASTRAR")
    assert d["itens"][0]["entrada"] is None and d["selecao"]["pendencias"] == []


def test_rascunho_e_parcelas(auth: TestClient, catalogo, db: Session):
    nota = importar(auth, 0)
    d = decisao(auth, nota)
    xml = len(d["parcelas"])
    r = auth.post(f"/api/notas/{nota}/parcelas", json={"vencimento": "2027-01-10", "valor": 15000})
    assert r.status_code == 201
    nova = next(p for p in r.json()["parcelas"] if not p["do_xml"])
    assert nova["situacao"] == "PREVISTA" and len(r.json()["parcelas"]) == xml + 1
    assert auth.delete(f"/api/notas/{nota}/parcelas/{nova['id']}").status_code == 200

    d = auth.post(f"/api/notas/{nota}/rascunho").json()
    assert d["estado_nota"] == "RASCUNHO" and d["rascunho_salvo_em"]
    assert auth.get("/api/notas/resumo").json()["por_estado"]["RASCUNHO"] == 1


def test_rejeitar(auth: TestClient, catalogo, db: Session):
    nota = importar(auth, 1)
    auth.post(f"/api/notas/{nota}/parcelas", json={"vencimento": "2027-01-10", "valor": 15000})
    r = auth.post(f"/api/notas/{nota}/rejeitar")
    assert r.json()["estado"] == "REJEITADA"
    assert {pa.situacao for pa in db.get(Nota, nota).parcelas} == {"CANCELADA"}
    assert db.get(Produto, catalogo["Ração"]).preco_venda == 10400
    assert auth.post(f"/api/notas/{nota}/aplicar", json={"autorizado": True}).status_code == 409


def test_falha_no_meio_nada_fica_gravado(auth: TestClient, catalogo, db: Session, monkeypatch):
    """Dec-10: erro na entrada de estoque do 2º item desfaz o preço do 1º, o cadastro e tudo mais."""
    nota = importar(auth, 1)
    original = estoque.movimentar
    chamadas = {"n": 0}

    def quebra(*args, **kwargs):
        chamadas["n"] += 1
        if chamadas["n"] == 2:
            raise RuntimeError("falha simulada")
        return original(*args, **kwargs)

    monkeypatch.setattr(estoque, "movimentar", quebra)
    with pytest.raises(RuntimeError):
        auth.post(f"/api/notas/{nota}/aplicar", json={"autorizado": True})

    db.expire_all()
    assert chamadas["n"] == 2
    assert db.get(Nota, nota).estado == "AGUARDANDO_APROVACAO"
    assert db.get(Produto, catalogo["Ração"]).preco_venda == 10400
    assert db.get(Produto, catalogo["Ração"]).estoque_atual == 0
    assert db.scalar(select(func.count()).select_from(MovimentoEstoque)) == 0
    assert db.scalar(select(func.count()).select_from(PrecoHistorico).where(PrecoHistorico.nota_id == nota)) == 0
    assert db.scalar(select(func.count()).select_from(Vinculo)) == 0
    assert {pa.situacao for pa in db.scalars(select(Parcela).where(Parcela.nota_id == nota))} <= {"PREVISTA"}


def test_precisa_autorizar(auth: TestClient, catalogo):
    nota = importar(auth, 1)
    assert auth.post(f"/api/notas/{nota}/aplicar", json={"autorizado": False}).status_code == 422
