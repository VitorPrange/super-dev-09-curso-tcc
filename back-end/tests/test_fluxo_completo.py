"""Encontro 11: o caminho inteiro da loja pelas rotas, como a banca vai ver.

importar XML → analisar → decidir → aplicar → etiquetas → vender → estornar → pagar a conta → fluxo de caixa,
e no fim o histórico, o início e o fornecedor contando a mesma história."""

from fastapi.testclient import TestClient
from scripts.xml_exemplo import EXEMPLOS, montar


def ok(r, codigo: int = 200) -> dict:
    assert r.status_code == codigo, r.text
    return r.json()


def test_fluxo_completo(auth: TestClient):
    # 1. Loja e categoria (primeiro acesso)
    ok(auth.put("/api/config/loja", json={"nome_loja": "Loja de Exemplo", "cnpj_loja": EXEMPLOS[3].dest, "contato_loja": None}))
    cat = ok(auth.post("/api/categorias", json={"nome": "Suplementos"}), 201)["id"]

    # 2. Importar a nota com parcelas (sal mineral, 30 sacos a R$ 95,00, 3 duplicatas de R$ 950,00)
    xml = montar(EXEMPLOS[3]).encode()
    nota = ok(auth.post("/api/notas/importar", files=[("arquivos", ("04.xml", xml, "text/xml"))]))[0]
    assert nota["status"] == "PRONTA", nota
    nid = nota["nota_id"]
    # a mesma nota de novo é reconhecida como duplicada
    assert ok(auth.post("/api/notas/importar", files=[("arquivos", ("04.xml", xml, "text/xml"))]))[0]["status"] == "DUPLICADA"

    # 3. Etapa 2: análise com preço sugerido pela margem global (30%)
    a = ok(auth.get(f"/api/notas/{nid}/analise"))
    item = a["itens"][0]
    assert item["estado"] == "NOVO" and item["preco_sugerido"] == 12350  # 95 × 1,30 (arredondamento desligado por padrão)

    # 4. Etapa 3: cadastrar o produto novo e aplicar
    d = ok(auth.get(f"/api/notas/{nid}/decisao"))
    assert len(d["parcelas"]) == 3 and not d["selecao"]["pode_aplicar"]
    iid = d["itens"][0]["item_id"]
    d = ok(auth.put(f"/api/notas/{nid}/itens/{iid}/escolha", json={"cadastro": {"categoria_id": cat, "nome": "Sal mineral 25 kg"}}))
    assert d["selecao"]["pode_aplicar"]
    ok(auth.post(f"/api/notas/{nid}/aplicar", json={"autorizado": True}))

    produto = ok(auth.get("/api/produtos", params={"q": "Sal mineral"}))["itens"][0]
    assert produto["estoque_atual"] == 30 and produto["preco_venda"] == item["preco_sugerido"]

    # 5. Etapa 4: etiquetas e conclusão
    ok(auth.post(f"/api/notas/{nid}/etiquetas/todas"))
    assert ok(auth.post(f"/api/notas/{nid}/concluir"))["estado"] == "CONCLUIDA"

    # 6. Venda rápida (o produto veio sem EAN: a venda é pelo nome, então vai direto pelo id)
    venda = ok(auth.post("/api/vendas", json={"itens": [{"produto_id": produto["id"], "quantidade": 2}], "forma_pagamento": "PIX"}), 201)
    assert venda["total"] == 2 * produto["preco_venda"]
    outra = ok(auth.post("/api/vendas", json={"itens": [{"produto_id": produto["id"], "quantidade": 1}], "forma_pagamento": "DINHEIRO"}), 201)
    ok(auth.post(f"/api/vendas/{outra['id']}/estornar", json={"motivo": "Cliente desistiu"}))
    assert ok(auth.get(f"/api/produtos/{produto['id']}"))["estoque_atual"] == 28

    # 7. Contas a pagar: as 3 duplicatas viraram contas; paga a primeira
    contas = ok(auth.get("/api/financeiro/contas"))["itens"]
    da_nota = [c for c in contas if c["nota_id"] == nid]
    assert [c["parcela_de"] for c in da_nota] == ["1/3", "2/3", "3/3"]
    ok(auth.post(f"/api/financeiro/contas/{da_nota[0]['id']}/pagar", json={"forma_pagamento": "BOLETO"}))

    # 8. Fluxo de caixa do dia: entrada das vendas, saída do estorno e do pagamento
    f = ok(auth.get("/api/financeiro/fluxo"))
    assert f["entradas"] == venda["total"] + outra["total"]
    assert f["saidas"] == outra["total"] + 95000
    assert f["previsto_saidas"] >= 0

    # 9. Todo mundo conta a mesma história
    tipos = {r["tipo"] for r in ok(auth.get("/api/historico", params={"por_pagina": 100}))["itens"]}
    assert {"NOTA_IMPORTADA", "NOTA_APLICADA", "NOTA_CONCLUIDA", "CADASTRO_PRODUTO", "VENDA", "PAGAMENTO"} <= tipos
    linha = ok(auth.get(f"/api/notas/{nid}/linha-do-tempo"))
    assert linha
    forn = ok(auth.get("/api/fornecedores"))["itens"][0]
    assert forn["produtos_vinculados"] == 1 and forn["contas_abertas"] == 2 * 95000
    movs = ok(auth.get("/api/estoque/movimentacoes", params={"produto_id": produto["id"]}))["itens"]
    assert [m["tipo"] for m in movs] == ["ESTORNO", "SAIDA_VENDA", "SAIDA_VENDA", "ENTRADA_NOTA"]
    inicio = ok(auth.get("/api/inicio"))
    assert inicio
