"""Encontro 5: regras de venda restrita, casamento, análise e menu ⋯ (N8)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Configuracao
from app.servicos.restrita import Dados, RegrasAtivas, avaliar
from scripts.xml_exemplo import EXEMPLOS, montar


# --- Regras (função pura) ---


def test_cada_regra_isolada():
    r = RegrasAtivas(ncms=["38089199"], categorias={7: "Defensivos"}, lista={"789"}, palavras=["veneno"], fornecedores={3: "X"})
    assert avaliar(Dados(ncm="38089199"), r).motivo == "NCM da lista (38089199)"
    assert not avaliar(Dados(ncm="38089190"), r).restrita  # só o código completo
    assert avaliar(Dados(categoria_id=7), r).motivo == "Categoria restrita (Defensivos)"
    assert avaliar(Dados(codigos={"789"}), r).motivo == "Lista importada (789)"
    assert avaliar(Dados(descricao="Isca VENENÔ rato"), RegrasAtivas(palavras=["Veneno"])).restrita
    assert avaliar(Dados(fornecedor_ids={3}), r).motivo == "Fornecedor marcado (X)"
    assert not avaliar(Dados(ncm="23099010", categoria_id=1, codigos={"1"}, descricao="ração"), r).restrita


def test_regra_desligada_nao_conta():
    assert not avaliar(Dados(ncm="38089199"), RegrasAtivas()).restrita


# --- API ---


@pytest.fixture
def catalogo(auth: TestClient) -> dict[str, int]:
    cat = auth.post("/api/categorias", json={"nome": "Alimento"}).json()["id"]
    ids = {}
    for nome, ean, preco in [
        ("Ração bovina 25 kg", "7891000100103", 10400),
        ("Farelo de soja 10 kg", "7891000100110", 5200),
        ("Milho triturado 25 kg", "7891000100127", 7800),
    ]:
        r = auth.post("/api/produtos", json={"nome": nome, "categoria_id": cat, "preco_venda": preco, "codigo_barras": ean})
        ids[nome.split()[0]] = r.json()["id"]
    ids["categoria"] = cat
    return ids


def importar(auth: TestClient, i: int) -> int:
    r = auth.post("/api/notas/importar", files=[("arquivos", ("n.xml", montar(EXEMPLOS[i]).encode(), "text/xml"))])
    return r.json()[0]["nota_id"]


def test_item_novo(auth: TestClient, catalogo):
    a = auth.get(f"/api/notas/{importar(auth, 0)}/analise").json()
    item = a["itens"][0]
    assert item["estado"] == "NOVO" and item["produto"] is None
    assert item["custo_unitario"] == 20.0
    assert item["preco_sugerido"] == 2600 and item["margem_usada"] == "GLOBAL"
    assert item["decisao"] == "CADASTRAR"
    assert a["contadores"]["propostas"] == 1


def test_custo_maior_casa_pelo_ean_e_sugere_aumento(auth: TestClient, catalogo):
    a = auth.get(f"/api/notas/{importar(auth, 1)}/analise").json()
    racao, farelo = a["itens"]
    assert racao["casado_por"] == "EAN" and racao["produto"]["id"] == catalogo["Ração"]
    assert racao["preco_sugerido"] == 10985 and racao["estado"] == "AUMENTO"  # 84,50 × 1,30
    assert farelo["estado"] == "AUMENTO" and farelo["decisao"] == "ATUALIZAR"


def test_custo_menor_e_reducao_comeca_mantida(auth: TestClient, catalogo):
    item = auth.get(f"/api/notas/{importar(auth, 2)}/analise").json()["itens"][0]
    assert item["preco_sugerido"] == 6760 and item["estado"] == "REDUCAO"
    assert item["decisao"] == "MANTER"


def test_margem_individual_travado_e_arredondamento(auth: TestClient, catalogo, db: Session):
    auth.post("/api/margens-individuais", json={"produto_id": catalogo["Ração"], "percentual": 40})
    auth.post("/api/precos-travados", json={"produto_id": catalogo["Farelo"]})
    db.get(Configuracao, 1).arredondar_precos = True
    db.flush()
    racao, farelo = auth.get(f"/api/notas/{importar(auth, 1)}/analise").json()["itens"]
    assert racao["margem_usada"] == "INDIVIDUAL"
    assert (racao["preco_calculado"], racao["preco_sugerido"]) == (11830, 11850)  # 84,50 × 1,40
    assert farelo["estado"] == "TRAVADO" and farelo["preco_sugerido"] is None
    a = auth.get(f"/api/notas/{importar(auth, 2)}/analise").json()
    assert a["contadores"]["travados"] == 0


def test_margem_da_nota_e_salvar_como_padrao(auth: TestClient, catalogo):
    nota = importar(auth, 0)
    a = auth.put(f"/api/notas/{nota}/margem", json={"percentual": 50}).json()
    assert a["itens"][0]["preco_sugerido"] == 3000 and a["itens"][0]["margem_usada"] == "NOTA"
    assert auth.get("/api/config/precos").json()["margem_global"] == 30.0
    auth.put(f"/api/notas/{nota}/margem", json={"percentual": 45, "salvar_como_padrao": True})
    assert auth.get("/api/config/precos").json()["margem_global"] == 45.0


def test_menu_preco_manual_terminar_em_e_restaurar(auth: TestClient, catalogo):
    nota = importar(auth, 1)
    item_id = auth.get(f"/api/notas/{nota}/analise").json()["itens"][0]["item_id"]
    url = f"/api/notas/{nota}/itens/{item_id}/preco"

    r = auth.patch(url, json={"acao": "TERMINAR_EM", "final": 90}).json()
    assert (r["preco_calculado"], r["preco_proposto"], r["final"]) == (10985, 10990, 90)
    r = auth.patch(url, json={"acao": "MANUAL", "preco": 9900}).json()
    assert (r["preco_proposto"], r["estado"], r["final"]) == (9900, "REDUCAO", None)
    r = auth.patch(url, json={"acao": "RESTAURAR"}).json()
    assert r["preco_proposto"] == 10985 and r["preco_manual"] is None
    assert auth.patch(url, json={"acao": "TERMINAR_EM", "final": 75}).status_code == 422


def test_ncm_restrito_fica_oculto_e_pode_ser_liberado(auth: TestClient, catalogo, db: Session):
    assert auth.post("/api/restritas/valores", json={"tipo": "NCM", "valor": "3808"}).status_code == 422
    auth.post("/api/restritas/valores", json={"tipo": "NCM", "valor": "3808.91.99"})
    nota = importar(auth, 7)
    a = auth.get(f"/api/notas/{nota}/analise").json()
    assert [i["x_prod"] for i in a["itens"]] == ["FARELO DE SOJA 10KG"]
    assert a["ocultos"][0]["restrita_motivo"] == "NCM da lista (38089199)"
    assert a["ocultos"][0]["preco_sugerido"] == 8450  # processado como os outros

    oculto = a["ocultos"][0]["item_id"]
    r = auth.post(f"/api/notas/{nota}/itens/{oculto}/nao-restrito").json()
    assert r["restrita"] is False
    assert len(auth.get(f"/api/notas/{nota}/analise").json()["itens"]) == 2

    db.get(Configuracao, 1).mostrar_restritos = False
    db.flush()
    auth.post("/api/restritas/valores", json={"tipo": "NCM", "valor": "23099010"})
    a = auth.get(f"/api/notas/{nota}/analise").json()
    assert a["ocultos"] == [] and a["contadores"]["ocultos"] == 0


def test_regras_reaplicar_aos_produtos(auth: TestClient, catalogo):
    auth.post("/api/restritas/valores", json={"tipo": "CATEGORIA", "valor": str(catalogo["categoria"])})
    assert auth.get("/api/restritas/previa").json() == {"passam_a_restritos": 3, "deixam_de_ser": 0}
    auth.post("/api/restritas/reaplicar")
    assert auth.get("/api/produtos").json()["total"] == 0
    assert auth.get("/api/produtos", params={"restrita": True}).json()["total"] == 3
    assert auth.get("/api/restritas").json()["produtos_restritos"] == 3


def test_regra_palavra_desligada_por_padrao(auth: TestClient, catalogo):
    auth.post("/api/restritas/valores", json={"tipo": "PALAVRA", "valor": "ração"})
    assert auth.get("/api/restritas/previa").json()["passam_a_restritos"] == 0
    opcoes = auth.get("/api/restritas").json()["opcoes"] | {"regra_palavra_ativa": True}
    auth.put("/api/restritas/opcoes", json=opcoes)
    assert auth.get("/api/restritas/previa").json()["passam_a_restritos"] == 1


def test_lista_csv(auth: TestClient, catalogo):
    csv = "codigo;descricao\n7891000100127;Milho\n\n7891000100110;Farelo\n".encode()
    r = auth.post("/api/restritas/lista", files={"arquivo": ("lista.csv", csv, "text/csv")})
    lista = next(g for g in r.json()["regras"] if g["tipo"] == "LISTA")
    assert {v["valor"] for v in lista["valores"]} == {"7891000100127", "7891000100110"}
    assert auth.get("/api/restritas/previa").json()["passam_a_restritos"] == 2


def test_validacao_dos_valores(auth: TestClient):
    assert auth.post("/api/restritas/valores", json={"tipo": "NCM", "valor": "1"}).status_code == 422
    assert auth.post("/api/restritas/valores", json={"tipo": "CATEGORIA", "valor": "999999"}).status_code == 422
    auth.post("/api/restritas/valores", json={"tipo": "NCM", "valor": "3808.91.99"})
    assert auth.post("/api/restritas/valores", json={"tipo": "NCM", "valor": "38089199"}).status_code == 409


def test_analise_so_para_nota_pendente(auth: TestClient, db):
    from app.models import Nota
    from app.models.enums import EstadoNota, OrigemNota

    nota = Nota(origem=OrigemNota.MANUAL, estado=EstadoNota.REJEITADA, arquivo_nome="x.xml")
    db.add(nota)
    db.flush()
    assert auth.get(f"/api/notas/{nota.id}/analise").status_code == 409
