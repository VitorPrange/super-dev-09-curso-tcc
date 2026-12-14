from app.servicos.abreviacao import expandir, pares


def test_aprende_do_nome_da_nota_real():
    assert pares("WHI SACHE AD ATUM 20X85G", "WHISKAS SACHE ADULTO ATUM") == [("WHI", "WHISKAS"), ("AD", "ADULTO")]


def test_ponto_e_codigo_no_meio():
    assert pares("SACHE WHISKAS LV20PG16 AD.CARNE 20X85g", "WHISKAS SACHE ADULTO CARNE 85G") == [("AD", "ADULTO")]


def test_ignora_acento():
    assert pares("RAC BOV 25KG", "RAÇÃO BOVINA 25 KG") == [("RAC", "RAÇÃO"), ("BOV", "BOVINA")]


def test_nao_aprende_o_que_nao_e_prefixo_nem_palavra_que_ficou():
    assert pares("PCT PETISCO OSSO", "PACOTE PETISCO OSSO") == []  # PCT não é começo de PACOTE
    assert pares("WHI SACHE", "WHI SACHE ATUM") == []  # nada sumiu
    assert pares("CAT NIP", "CAT NIP ABACATE") == []


def test_respeita_a_ordem():
    # FIL não pode voltar para FILHOTE, que vem antes de FRANGO, depois de ter usado FRANGO.
    assert pares("FRA FIL", "FILHOTE FRANGO") == [("FRA", "FRANGO")]


def test_expandir():
    mapa = {"WHI": "WHISKAS", "AD": "ADULTO"}
    assert expandir("WHI SACHE AD SALMAO 85G", mapa) == "WHISKAS SACHE ADULTO SALMAO 85G"
    assert expandir("SACHE WHISKAS LV20PG16 AD.CARNE", mapa) == "SACHE WHISKAS LV20PG16 ADULTO CARNE"
    assert expandir("ADUBO", mapa) == "ADUBO"  # só palavra inteira


def test_renomear_produto_ensina_e_da_para_apagar(auth):
    cat = auth.post("/api/categorias", json={"nome": "Pet"}).json()["id"]
    p = auth.post("/api/produtos", json={"nome": "WHI SACHE AD ATUM 20X85g", "categoria_id": cat, "preco_venda": 350}).json()
    r = auth.put(f"/api/produtos/{p['id']}", json={"nome": "Whiskas Sache Adulto Atum", "categoria_id": cat, "preco_venda": 350})
    assert r.status_code == 200, r.text
    lista = auth.get("/api/abreviacoes").json()
    assert {(a["curta"], a["longa"]) for a in lista} == {("WHI", "WHISKAS"), ("AD", "ADULTO")}

    # Ensinar à mão troca a palavra; apagar tira da lista.
    assert auth.post("/api/abreviacoes", json={"curta": "ad", "longa": "adulto."}).status_code == 201
    assert auth.post("/api/abreviacoes", json={"curta": "A1", "longa": "X"}).status_code == 422
    ad = next(a for a in auth.get("/api/abreviacoes").json() if a["curta"] == "AD")
    assert ad["longa"] == "ADULTO."
    assert auth.delete(f"/api/abreviacoes/{ad['id']}").status_code == 204
    assert [a["curta"] for a in auth.get("/api/abreviacoes").json()] == ["WHI"]
