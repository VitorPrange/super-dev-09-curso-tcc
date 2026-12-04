"""Encontro 7: etiquetas (N3), detalhe da nota (N4), histórico (H1), início e sino (X4)."""

from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Parcela
from app.models.enums import SituacaoParcela
from tests.test_analise import catalogo, importar  # noqa: F401


def aplicada(auth: TestClient, i: int = 1) -> int:
    nota = importar(auth, i)
    r = auth.post(f"/api/notas/{nota}/aplicar", json={"autorizado": True})
    assert r.status_code == 200, r.text
    return nota


def test_etiquetas_e_concluir(auth: TestClient, catalogo):
    nota = aplicada(auth)  # 2 aumentos
    e = auth.get(f"/api/notas/{nota}/etiquetas").json()
    assert e["total"] == 2 and e["atualizadas"] == 0
    racao = next(i for i in e["itens"] if i["nome"].startswith("Ração"))
    assert (racao["preco_antes"], racao["preco_novo"]) == (10400, 10985)
    assert "quantidade" not in racao  # N3 é só lembrete: não imprime, não conta etiquetas

    e = auth.patch(f"/api/notas/{nota}/etiquetas/{racao['produto_id']}", json={"atualizada": True}).json()
    assert e["atualizadas"] == 1
    assert auth.post(f"/api/notas/{nota}/etiquetas/todas").json()["atualizadas"] == 2

    assert auth.post(f"/api/notas/{nota}/concluir").json()["estado"] == "CONCLUIDA"
    tl = auth.get(f"/api/notas/{nota}/linha-do-tempo").json()
    assert [t["titulo"] for t in tl] == ["XML importado", "Aberta para análise", "Confirmada e aplicada", "Etiquetas atualizadas"]
    assert all(t["feito"] for t in tl)


def test_etiquetas_so_depois_de_aplicar(auth: TestClient, catalogo):
    nota = importar(auth, 1)
    assert auth.get(f"/api/notas/{nota}/etiquetas").status_code == 409


def test_abas_do_detalhe(auth: TestClient, catalogo):
    nota = aplicada(auth)
    d = auth.get(f"/api/notas/{nota}/decisoes").json()
    assert d[0]["decisao"] == "ATUALIZAR" and d[0]["preco_antes"] == 10400 and d[0]["preco_depois"] == 10985
    assert d[0]["produto_nome"] == "Ração bovina 25 kg"
    mov = auth.get(f"/api/notas/{nota}/estoque").json()
    assert len(mov) == 2 and mov[0]["quantidade"] > 0
    assert auth.get(f"/api/notas/{nota}").json()["itens"][0]["produto_id"] == catalogo["Ração"]


def test_historico_filtros(auth: TestClient, catalogo):
    nota = aplicada(auth)
    auth.post(f"/api/notas/{nota}/concluir")
    h = auth.get("/api/historico", params={"tipo": "NOTA"}).json()
    assert [r["tipo"] for r in h["itens"]][:2] == ["NOTA_CONCLUIDA", "NOTA_APLICADA"]
    assert h["itens"][0]["dia"] == date.today().isoformat() and h["itens"][0]["usuario_nome"]
    precos = auth.get("/api/historico", params={"tipo": "ALTERACAO_PRECO", "q": "Ração"}).json()
    assert precos["total"] == 1
    assert auth.get("/api/historico", params={"de": (date.today() + timedelta(days=1)).isoformat()}).json()["total"] == 0


def test_inicio(auth: TestClient, catalogo, db: Session):
    i = auth.get("/api/inicio").json()
    assert i["primeiro_acesso"] is False and i["cartoes"]["produtos"] == 3
    assert i["cartoes"]["baixo_estoque"] == 3  # tudo zerado
    assert i["ultima_nota"] is None
    assert i["margem"]["exemplo_calculado"] == 9750

    importar(auth, 1)
    i = auth.get("/api/inicio").json()
    assert i["cartoes"]["notas_novas"] == 1 and i["cartoes"]["propostas_preco"] == 2
    assert i["ultima_nota"]["fornecedor_nome"] and i["outras_pendentes"] == 0


def test_inicio_primeiro_acesso(auth: TestClient):
    assert auth.get("/api/inicio").json()["primeiro_acesso"] is True


def test_sino(auth: TestClient, catalogo, db: Session):
    importar(auth, 1)
    db.add(Parcela(vencimento=date.today() - timedelta(days=1), valor=100, situacao=SituacaoParcela.ABERTA))
    db.flush()
    a = auth.get("/api/avisos").json()
    tipos = {x["tipo"] for x in a["itens"]}
    assert {"NOTAS_NOVAS", "ESTOQUE_BAIXO", "CONTA_ATRASADA"} <= tipos
    assert a["nao_lidos"] == len(a["itens"])
    a = auth.post("/api/avisos/lidos").json()
    assert a["nao_lidos"] == 0, a


def test_desfazer_precos_da_nota(auth: TestClient, catalogo):
    nota = importar(auth, 1)
    assert auth.get(f"/api/notas/{nota}/desfazer-precos").status_code == 409  # ainda não confirmada
    auth.post(f"/api/notas/{nota}/aplicar", json={"autorizado": True})
    previa = auth.get(f"/api/notas/{nota}/desfazer-precos").json()
    assert previa["total_pode"] == 2
    # Um dos produtos teve o preço mudado à mão depois da nota: esse fica como está.
    outro = next(i for i in previa["itens"] if not i["nome"].startswith("Ração"))
    p = auth.get(f"/api/produtos/{outro['produto_id']}").json()
    auth.put(f"/api/produtos/{outro['produto_id']}", json={
        "nome": p["nome"], "categoria_id": p["categoria"]["id"], "unidade_venda": p["unidade_venda"],
        "preco_venda": 99900, "estoque_minimo": p["estoque_minimo"]})
    r = auth.post(f"/api/notas/{nota}/desfazer-precos")
    assert r.status_code == 200, r.text
    assert auth.get(f"/api/produtos/{catalogo['Ração']}").json()["preco_venda"] == 10400
    assert auth.get(f"/api/produtos/{outro['produto_id']}").json()["preco_venda"] == 99900
    h = auth.get("/api/historico", params={"q": "desfeitos"}).json()["itens"]
    assert len(h) == 1 and h[0]["descricao"].endswith("desfeitos (1 produto)")
    assert auth.post(f"/api/notas/{nota}/desfazer-precos").status_code == 409  # nada mais para desfazer
