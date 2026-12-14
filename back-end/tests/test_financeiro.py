"""Encontro 9: contas a pagar, pagamento e reabertura, lançamentos, fluxo de caixa e fornecedores."""

from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Lancamento, Parcela, Vinculo
from tests.test_aplicar import decisao, escolher
from tests.test_analise import catalogo, importar  # noqa: F401

HOJE = date.today()


def nota_aplicada(auth: TestClient, catalogo) -> int:
    nota = importar(auth, 0)
    item = decisao(auth, nota)["itens"][0]
    escolher(auth, nota, item["item_id"], decisao="VINCULAR", vincular_produto_id=catalogo["Milho"], fator=1)
    auth.post(f"/api/notas/{nota}/parcelas", json={"vencimento": (HOJE - timedelta(days=3)).isoformat(), "valor": 5000})
    r = auth.post(f"/api/notas/{nota}/aplicar", json={"autorizado": True})
    assert r.status_code == 200, r.text
    return nota


def test_conta_manual_pagar_e_reabrir(auth: TestClient, db: Session):
    r = auth.post("/api/financeiro/contas", json={"descricao": "Conta de luz", "vencimento": HOJE.isoformat(), "valor": 22000})
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["manual"] and c["situacao"] == "VENCE_HOJE"
    assert auth.get("/api/financeiro/contas/resumo").json()["vencem_hoje"] == {"valor": 22000, "quantidade": 1}

    futuro = (HOJE + timedelta(days=1)).isoformat()
    assert auth.post(f"/api/financeiro/contas/{c['id']}/pagar", json={"forma_pagamento": "PIX", "data": futuro}).status_code == 422
    r = auth.post(f"/api/financeiro/contas/{c['id']}/pagar", json={"forma_pagamento": "PIX", "valor_pago": 21500})
    assert r.status_code == 200, r.text
    assert r.json()["situacao"] == "PAGA" and r.json()["valor_pago"] == 21500
    assert auth.post(f"/api/financeiro/contas/{c['id']}/pagar", json={"forma_pagamento": "PIX"}).status_code == 409
    lanc = db.scalar(select(Lancamento).where(Lancamento.parcela_id == c["id"]))
    assert (lanc.tipo, lanc.valor, lanc.origem, lanc.categoria) == ("DESPESA", 21500, "PAGAMENTO", "Outros")
    assert auth.get("/api/financeiro/contas", params={"situacao": "PAGAS"}).json()["total"] == 1
    assert auth.get("/api/financeiro/contas/resumo").json()["pagas_no_mes"]["valor"] == 21500
    # pagamento não se estorna em Lançamentos: reabre-se a conta
    assert auth.post(f"/api/financeiro/lancamentos/{lanc.id}/estornar", json={}).status_code == 409

    r = auth.post(f"/api/financeiro/contas/{c['id']}/reabrir", json={"motivo": "Pago em duplicidade"})
    assert r.json()["situacao"] == "VENCE_HOJE" and r.json()["paga_em"] is None
    estorno = db.scalar(select(Lancamento).where(Lancamento.estorno_de_id == lanc.id))
    assert estorno.tipo == "RECEITA" and estorno.valor == 21500
    # pagar de novo e reabrir de novo estorna o pagamento novo, não o antigo
    auth.post(f"/api/financeiro/contas/{c['id']}/pagar", json={"forma_pagamento": "DINHEIRO"})
    assert auth.post(f"/api/financeiro/contas/{c['id']}/reabrir", json={}).status_code == 200
    assert auth.get("/api/historico", params={"tipo": "PAGAMENTO"}).json()["total"] == 4


def test_parcelas_da_nota_viram_contas(auth: TestClient, catalogo):
    nota = nota_aplicada(auth, catalogo)
    contas = auth.get("/api/financeiro/contas").json()["itens"]
    da_nota = [c for c in contas if c["nota_id"] == nota]
    assert da_nota and all(not c["manual"] for c in da_nota)
    atrasada = next(c for c in da_nota if c["valor"] == 5000)
    assert atrasada["situacao"] == "ATRASADA" and atrasada["dias_atraso"] == 3
    assert atrasada["parcela_de"] and atrasada["parcela_de"].startswith("1/")
    assert atrasada["fornecedor_nome"]
    assert auth.get("/api/financeiro/contas", params={"situacao": "ATRASADAS"}).json()["total"] == 1
    assert auth.get("/api/financeiro/contas", params={"origem": "MANUAL"}).json()["total"] == 0
    r = auth.post(f"/api/financeiro/contas/{atrasada['id']}/pagar", json={"forma_pagamento": "BOLETO"})
    assert r.status_code == 200
    lanc = auth.get("/api/financeiro/lancamentos", params={"origem": ["PAGAMENTO"]}).json()["itens"][0]
    assert lanc["categoria"] == "Fornecedores" and lanc["travado"] and lanc["descricao"].startswith("Pagamento NF")


def test_lancamento_manual_e_estorno(auth: TestClient):
    r = auth.post("/api/financeiro/lancamentos", json={
        "tipo": "DESPESA", "descricao": "Embalagens", "valor": 8600, "categoria": "Embalagens", "forma_pagamento": "DINHEIRO",
    })
    assert r.status_code == 201, r.text
    lanc = r.json()
    assert not lanc["travado"] and lanc["origem"] == "MANUAL"
    assert "Embalagens" in auth.get("/api/financeiro/categorias").json()
    r = auth.post(f"/api/financeiro/lancamentos/{lanc['id']}/estornar", json={"motivo": "Lançado errado"})
    assert r.status_code == 200 and r.json()["tipo"] == "RECEITA" and r.json()["estorno_de_id"] == lanc["id"]
    assert auth.post(f"/api/financeiro/lancamentos/{lanc['id']}/estornar", json={}).status_code == 409
    assert auth.post(f"/api/financeiro/lancamentos/{r.json()['id']}/estornar", json={}).status_code == 409
    lista = auth.get("/api/financeiro/lancamentos", params={"q": "Embalagens"}).json()
    assert lista["total"] == 2 and any(x["estornado"] for x in lista["itens"])


def test_fluxo_de_caixa(auth: TestClient):
    ontem = (HOJE - timedelta(days=1)).isoformat()
    auth.post("/api/financeiro/lancamentos", json={"tipo": "RECEITA", "descricao": "Fiado recebido", "valor": 10000,
                                                    "categoria": "Vendas", "data": ontem})
    auth.post("/api/financeiro/lancamentos", json={"tipo": "DESPESA", "descricao": "Água", "valor": 3000, "categoria": "Água"})
    auth.post("/api/financeiro/contas", json={"descricao": "Aluguel", "vencimento": (HOJE + timedelta(days=2)).isoformat(), "valor": 50000})
    de, ate = HOJE - timedelta(days=5), HOJE + timedelta(days=5)
    f = auth.get("/api/financeiro/fluxo", params={"de": de.isoformat(), "ate": ate.isoformat()}).json()
    assert (f["entradas"], f["saidas"], f["saldo_periodo"]) == (10000, 3000, 7000)
    assert f["previsto_saidas"] == 50000 and f["saldo_previsto"] == f["saldo_inicial"] + 7000 - 50000
    assert len(f["dias"]) == 11 and sum(d["saidas_previstas"] for d in f["dias"]) == 50000
    assert f["movimentos"][0]["origem"] == "PREVISTO"
    so = auth.get("/api/financeiro/fluxo", params={"de": de.isoformat(), "ate": ate.isoformat(), "previsto": False}).json()
    assert so["previsto_saidas"] == 0 and len(so["movimentos"]) == 2
    assert auth.get("/api/financeiro/fluxo", params={"de": ate.isoformat(), "ate": de.isoformat()}).status_code == 422


def test_fornecedores(auth: TestClient, catalogo, db: Session):
    nota_aplicada(auth, catalogo)
    lista = auth.get("/api/fornecedores").json()
    assert lista["total"] == 1
    f = lista["itens"][0]
    assert f["produtos_vinculados"] == 1 and f["notas"] == 1 and f["contas_abertas"] > 0 and f["ultima_nota_numero"]
    assert auth.get("/api/fornecedores", params={"q": f["cnpj"][:6]}).json()["total"] == 1
    assert auth.get("/api/fornecedores", params={"q": "nada-disso"}).json()["total"] == 0

    r = auth.patch(f"/api/fornecedores/{f['id']}", json={"apelido": "AgroVale"})
    assert r.json()["apelido"] == "AGROVALE"  # apelido sempre em maiúsculas
    assert auth.get("/api/financeiro/contas", params={"fornecedor_id": f["id"]}).json()["itens"][0]["fornecedor_nome"] == "AGROVALE"

    v = auth.get(f"/api/fornecedores/{f['id']}/vinculos").json()
    assert len(v) == 1 and v[0]["produto_id"] == catalogo["Milho"]
    r = auth.patch(f"/api/fornecedores/{f['id']}/vinculos/{v[0]['id']}", json={"fator_conversao": 12})
    assert r.json()["fator_conversao"] == 12
    assert len(auth.get(f"/api/fornecedores/{f['id']}/notas").json()) == 1
    assert auth.get(f"/api/fornecedores/{f['id']}/contas").json()
    assert auth.delete(f"/api/fornecedores/{f['id']}/vinculos/{v[0]['id']}").status_code == 204
    assert db.scalar(select(Vinculo).where(Vinculo.id == v[0]["id"])) is None
    assert auth.get("/api/fornecedores/999999").status_code == 404
    assert db.scalar(select(Parcela).limit(1)) is not None


def test_pagar_conta_em_partes(auth: TestClient, db: Session):
    c = auth.post("/api/financeiro/contas", json={"descricao": "Boleto", "vencimento": HOJE.isoformat(), "valor": 30000}).json()
    url = f"/api/financeiro/contas/{c['id']}"
    # uma parte do valor: a conta continua em aberto com o resto
    r = auth.post(f"{url}/pagar", json={"forma_pagamento": "PIX", "valor_pago": 10000, "quitar": False})
    assert r.status_code == 200, r.text
    assert r.json()["situacao"] == "VENCE_HOJE" and r.json()["valor_pago"] == 10000 and r.json()["falta"] == 20000
    assert auth.get("/api/financeiro/contas/resumo").json()["vencem_hoje"]["valor"] == 20000
    # "parte" igual ou maior do que falta não vale
    assert auth.post(f"{url}/pagar", json={"forma_pagamento": "PIX", "valor_pago": 20000, "quitar": False}).status_code == 422
    # sem valor: paga o que falta e fecha a conta
    r = auth.post(f"{url}/pagar", json={"forma_pagamento": "DINHEIRO"})
    assert r.json()["situacao"] == "PAGA" and r.json()["valor_pago"] == 30000 and r.json()["falta"] == 0
    lancs = list(db.scalars(select(Lancamento).where(Lancamento.parcela_id == c["id"]).order_by(Lancamento.id)))
    assert [lanc.valor for lanc in lancs] == [10000, 20000]
    assert lancs[0].descricao.endswith("(parte)")
    # desfazer volta tudo: as duas despesas ganham estorno
    r = auth.post(f"{url}/reabrir", json={})
    assert r.json()["valor_pago"] is None and r.json()["falta"] == 30000
    assert db.scalar(select(func.count()).select_from(Lancamento).where(Lancamento.estorno_de_id.in_([x.id for x in lancs]))) == 2


def test_fluxo_filtra_vendas_ou_contas(auth: TestClient):
    c = auth.post("/api/financeiro/contas", json={"descricao": "Luz", "vencimento": HOJE.isoformat(), "valor": 5000}).json()
    auth.post(f"/api/financeiro/contas/{c['id']}/pagar", json={"forma_pagamento": "PIX"})
    r = auth.post("/api/vendas/so-valor", json={"valor": 2000, "forma_pagamento": "DINHEIRO"})
    assert r.status_code in (200, 201), r.text
    def fluxo(**p):
        return auth.get("/api/financeiro/fluxo", params={"de": HOJE.isoformat(), "ate": HOJE.isoformat(), **p}).json()
    assert (fluxo()["entradas"], fluxo()["saidas"]) == (2000, 5000)
    assert (fluxo(grupo="VENDAS")["entradas"], fluxo(grupo="VENDAS")["saidas"]) == (2000, 0)
    assert (fluxo(grupo="CONTAS")["entradas"], fluxo(grupo="CONTAS")["saidas"]) == (0, 5000)
