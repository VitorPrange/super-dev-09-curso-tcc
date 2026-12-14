import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Configuracao, MovimentoEstoque, RegistroHistorico
from app.models.enums import TipoMovimento


@pytest.fixture
def cat(auth: TestClient) -> int:
    return auth.post("/api/categorias", json={"nome": "Alimento"}).json()["id"]


def novo(auth: TestClient, cat: int, **extra) -> dict:
    dados = {"nome": "Ração 25 kg", "categoria_id": cat, "preco_venda": 12990} | extra
    r = auth.post("/api/produtos", json=dados)
    assert r.status_code == 201, r.text
    return r.json()


def test_cadastro_com_estoque_inicial(auth: TestClient, cat: int, db: Session):
    p = novo(auth, cat, estoque_inicial=10, estoque_minimo=3, codigo_barras="7891234567895")
    assert p["estoque_atual"] == 10
    assert p["situacao_estoque"] == "NORMAL"
    assert p["movimentos"][0]["tipo"] == "SALDO_INICIAL"
    assert p["movimentos"][0]["saldo_apos"] == 10
    assert p["historico_precos"][0]["origem"] == "CADASTRO"
    assert p["historico_precos"][0]["preco_anterior"] is None
    assert db.scalar(select(RegistroHistorico).where(RegistroHistorico.entidade_id == p["id"]))


def test_sem_estoque_inicial_nao_gera_movimento(auth: TestClient, cat: int, db: Session):
    p = novo(auth, cat)
    assert p["movimentos"] == []
    assert p["situacao_estoque"] == "SEM"


def test_codigo_de_barras_repetido_diz_quem_usa(auth: TestClient, cat: int):
    novo(auth, cat, codigo_barras="7891234567895")
    r = auth.post(
        "/api/produtos",
        json={"nome": "Outro", "categoria_id": cat, "preco_venda": 100, "codigo_barras": "7891234567895"},
    )
    assert r.status_code == 409
    assert r.json()["detail"]["mensagem"] == "Código de barras já usado por RAÇÃO 25 KG"


def test_validacoes(auth: TestClient, cat: int):
    base = {"nome": "X", "categoria_id": cat, "preco_venda": 100}
    for ruim in (
        {"preco_venda": -1},
        {"codigo_barras": "abc"},
        {"ncm": "123"},
        {"nome": "  "},
        {"estoque_inicial": -1},
    ):
        assert auth.post("/api/produtos", json=base | ruim).status_code == 422, ruim
    assert auth.post("/api/produtos", json=base | {"categoria_id": 999999}).status_code == 422


def test_editar_preco_grava_historico_e_estoque_nao_muda(auth: TestClient, cat: int):
    p = novo(auth, cat, estoque_inicial=5)
    dados = {"nome": "Ração 25 kg Premium", "categoria_id": cat, "preco_venda": 13990}
    r = auth.put(f"/api/produtos/{p['id']}", json=dados)
    assert r.status_code == 200
    d = r.json()
    assert d["nome"] == "RAÇÃO 25 KG PREMIUM"  # nome sempre em maiúsculas
    assert d["estoque_atual"] == 5
    assert [h["origem"] for h in d["historico_precos"]] == ["MANUAL", "CADASTRO"]
    assert d["historico_precos"][0]["preco_anterior"] == 12990


def test_travado_e_margem_pelo_cadastro_e_pela_lista(auth: TestClient, cat: int):
    p = novo(auth, cat, preco_travado=True, margem_individual=40)
    assert p["preco_travado"] is True and p["margem_individual"] == 40.0

    travados = auth.get("/api/precos-travados").json()
    assert travados[0]["produto_id"] == p["id"] and travados[0]["preco"] == 12990

    assert auth.delete(f"/api/precos-travados/{p['id']}").status_code == 204
    assert auth.get("/api/precos-travados").json() == []
    assert auth.post("/api/precos-travados", json={"produto_id": p["id"]}).status_code == 201
    assert auth.post("/api/precos-travados", json={"produto_id": p["id"]}).status_code == 409

    assert auth.put(f"/api/margens-individuais/{p['id']}", json={"percentual": 35}).json()["percentual"] == 35.0
    assert auth.delete(f"/api/margens-individuais/{p['id']}").status_code == 204
    assert auth.get(f"/api/produtos/{p['id']}").json()["margem_individual"] is None
    r = auth.post("/api/margens-individuais", json={"produto_id": p["id"], "percentual": 25.5})
    assert r.status_code == 201


def test_preco_travado_acompanha_edicao_manual(auth: TestClient, cat: int):
    p = novo(auth, cat, preco_travado=True)
    auth.put(
        f"/api/produtos/{p['id']}",
        json={"nome": p["nome"], "categoria_id": cat, "preco_venda": 15000, "preco_travado": True},
    )
    assert auth.get("/api/precos-travados").json()[0]["preco"] == 15000


def test_lista_filtros_e_busca(auth: TestClient, cat: int):
    a = novo(auth, cat, nome="Milho 20 kg", estoque_inicial=2, estoque_minimo=5, codigo_barras="7890000000017")
    novo(auth, cat, nome="Farelo", estoque_inicial=50, estoque_minimo=5)
    novo(auth, cat, nome="Sal mineral")

    def nomes(**params):
        return [i["nome"] for i in auth.get("/api/produtos", params=params).json()["itens"]]

    assert nomes() == ["FARELO", "MILHO 20 KG", "SAL MINERAL"]
    assert nomes(q="milho") == ["MILHO 20 KG"]
    assert nomes(q="7890000000017") == ["MILHO 20 KG"]
    assert nomes(estoque="BAIXO") == ["MILHO 20 KG"]
    assert nomes(estoque="SEM") == ["SAL MINERAL"]
    assert nomes(estoque="NORMAL") == ["FARELO"]
    assert nomes(ordenar="-estoque")[0] == "FARELO"

    pagina = auth.get("/api/produtos", params={"por_pagina": 2, "pagina": 2}).json()
    assert pagina["total"] == 3 and len(pagina["itens"]) == 1

    auth.post(f"/api/produtos/{a['id']}/desativar")
    assert "MILHO 20 KG" not in nomes()
    assert "MILHO 20 KG" in nomes(incluir_inativos=True)


def test_venda_restrita_d14(auth: TestClient, cat: int, db: Session):
    r = novo(auth, cat, nome="Defensivo", restrita_marca="RESTRITO")
    novo(auth, cat, nome="Livre")

    lista = lambda **p: [i["nome"] for i in auth.get("/api/produtos", params=p).json()["itens"]]  # noqa: E731
    assert lista() == ["LIVRE"]
    assert lista(restrita=True) == ["DEFENSIVO"]
    assert auth.get(f"/api/produtos/{r['id']}").json()["restrita_marca"] == "RESTRITO"

    db.get(Configuracao, 1).mostrar_restritos = False
    db.flush()
    assert auth.get("/api/produtos", params={"restrita": True}).status_code == 400
    assert lista() == ["LIVRE"]
    assert auth.get(f"/api/produtos/{r['id']}").status_code == 404


def test_movimento_guarda_saldo(auth: TestClient, cat: int, db: Session):
    p = novo(auth, cat, estoque_inicial=3)
    m = db.scalar(select(MovimentoEstoque).where(MovimentoEstoque.produto_id == p["id"]))
    assert m.tipo is TipoMovimento.SALDO_INICIAL and m.usuario_id is not None


def test_exportar_planilhas_com_filtros(auth: TestClient, cat: int):
    novo(auth, cat, nome="Ração 25 kg", estoque_inicial=10, preco_venda=12990)
    novo(auth, cat, nome="Adubo 1 kg", preco_venda=1550)
    r = auth.get("/api/produtos/exportar", params={"q": "ração"})
    assert r.status_code == 200, r.text
    assert "attachment" in r.headers["content-disposition"]
    texto = r.content.decode("utf-8-sig")
    linhas = texto.strip().split("\r\n")
    assert linhas[0].startswith("Produto;Categoria")
    assert len(linhas) == 2 and "RAÇÃO 25 KG" in linhas[1] and "129,90" in linhas[1] and "Adubo" not in texto

    r = auth.get("/api/estoque/movimentacoes/exportar")
    assert r.status_code == 200, r.text
    texto = r.content.decode("utf-8-sig")
    assert texto.startswith("Data;Produto") and "Saldo inicial" in texto and "RAÇÃO 25 KG" in texto
