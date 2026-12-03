"""Leitura do XML (função pura) e importação pela API."""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.servicos import nfe
from scripts.xml_exemplo import EXEMPLOS, FORNECEDOR_A, Exemplo, montar


def xml(i: int) -> bytes:
    return montar(EXEMPLOS[i]).encode()


# --- Leitura ---


def test_le_cabecalho_itens_e_totais():
    lida = nfe.ler(xml(1))  # 02-custo-maior
    assert lida.chave == EXEMPLOS[1].chave and len(lida.chave) == 44
    assert lida.numero == "102" and lida.serie == "1"
    assert lida.emitente_documento == FORNECEDOR_A[0]
    assert lida.emitente_nome == FORNECEDOR_A[1]
    assert lida.valor_total == 20 * 8450 + 10 * 4320
    assert lida.protocolo and lida.autorizada_em
    item = lida.itens[0]
    assert (item.n_item, item.c_prod, item.c_ean) == (1, "RB25", "7891000100103")
    assert item.q_com == Decimal("20") and item.v_un_com == Decimal("84.5")
    assert item.v_prod == 169000


def test_parcelas():
    lida = nfe.ler(xml(3))
    assert [(d.numero, d.vencimento, d.valor) for d in lida.duplicatas] == [
        ("001", date(2026, 12, 24), 95000),
        ("002", date(2027, 1, 23), 95000),
        ("003", date(2027, 2, 22), 95000),
    ]
    assert nfe.ler(xml(4)).duplicatas == []


def test_sem_gtin_vira_nulo():
    lida = nfe.ler(xml(5))
    assert [i.c_ean for i in lida.itens] == [None, None]
    assert lida.itens[0].u_com == "KG"


@pytest.mark.parametrize(
    ("conteudo", "codigo"),
    [
        (b"isto nao e xml", "NAO_XML"),
        (b"<a><b></a>", "NAO_XML"),
        (b"<?xml version='1.0'?><pedido><item/></pedido>", "NAO_NFE"),
        (montar(Exemplo("x", 1, FORNECEDOR_A, [])).encode(), "SEM_ITENS"),
    ],
)
def test_erros_de_leitura(conteudo: bytes, codigo: str):
    with pytest.raises(nfe.ErroLeitura) as e:
        nfe.ler(conteudo)
    assert e.value.codigo == codigo


def test_bloqueia_entidade_externa():
    """XXE: a entidade não pode ser resolvida (nem ler arquivo, nem rede)."""
    ataque = b"""<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///c:/windows/win.ini">]>
<NFe xmlns="http://www.portalfiscal.inf.br/nfe"><infNFe Id="NFe&e;"/></NFe>"""
    with pytest.raises(nfe.ErroLeitura):
        nfe.ler(ataque)


def test_centavos():
    assert nfe.centavos("129.90") == 12990
    assert nfe.centavos("0.005") == 1
    assert nfe.centavos(None) is None


# --- API ---


def enviar(auth: TestClient, *arquivos: tuple[str, bytes]):
    r = auth.post("/api/notas/importar", files=[("arquivos", (n, c, "text/xml")) for n, c in arquivos])
    assert r.status_code == 200, r.text
    return r.json()


def test_importar_varios_com_duplicada_e_erro(auth: TestClient):
    res = enviar(auth, ("01.xml", xml(0)), ("09.xml", xml(0)), ("10.xml", b"texto"), ("04.xml", xml(3)))
    assert [r["status"] for r in res] == ["PRONTA", "DUPLICADA", "ERRO", "PRONTA"]
    assert res[1]["duplicada_de_id"] == res[0]["nota_id"]
    assert res[1]["mensagem"].startswith("Duplicada — já importada em")
    assert res[2]["mensagem"] == "O arquivo não é um XML válido"

    lista = auth.get("/api/notas").json()
    assert lista["total"] == 4
    estados = {n["id"]: n["estado"] for n in lista["itens"]}
    assert estados[res[0]["nota_id"]] == "AGUARDANDO_APROVACAO"
    assert estados[res[1]["nota_id"]] == "COM_ERRO"

    resumo = auth.get("/api/notas/resumo").json()
    assert resumo["pendentes"] == 2 and resumo["por_estado"]["COM_ERRO"] == 2


def test_fornecedor_criado_uma_vez_e_reaproveitado(auth: TestClient):
    a = enviar(auth, ("01.xml", xml(0)))[0]
    b = enviar(auth, ("02.xml", xml(1)))[0]
    na = auth.get(f"/api/notas/{a['nota_id']}").json()
    nb = auth.get(f"/api/notas/{b['nota_id']}").json()
    assert na["fornecedor_id"] == nb["fornecedor_id"] is not None
    assert na["fornecedor_nome"] == FORNECEDOR_A[1]


def test_detalhe_itens_parcelas_e_xml(auth: TestClient):
    r = enviar(auth, ("04.xml", xml(3)))[0]
    d = auth.get(f"/api/notas/{r['nota_id']}").json()
    assert d["itens"][0]["x_prod"] == "SAL MINERAL BOVINO 25KG"
    assert [p["situacao"] for p in d["parcelas"]] == ["PREVISTA"] * 3
    baixado = auth.get(f"/api/notas/{r['nota_id']}/xml")
    assert baixado.headers["content-disposition"].endswith(f'NFe{d["chave"]}.xml"')
    assert nfe.ler(baixado.content).chave == d["chave"]


def test_filtros_e_busca(auth: TestClient):
    enviar(auth, ("01.xml", xml(0)), ("04.xml", xml(3)), ("10.xml", b"x"))
    ids = lambda **p: [n["numero"] for n in auth.get("/api/notas", params=p).json()["itens"]]  # noqa: E731
    assert ids(q="104") == ["104"]
    assert ids(q="NUTRICAO") == ["104"]
    assert ids(estado="COM_ERRO") == [None]
    assert len(ids(pendentes=True)) == 2


def test_aviso_destinatario_diferente(auth: TestClient):
    auth.put("/api/config/loja", json={"nome_loja": "Loja", "cnpj_loja": "99999999000191"})
    r = enviar(auth, ("01.xml", xml(0)))[0]
    assert r["status"] == "PRONTA" and "diferente do CNPJ da loja" in r["aviso"]


def test_descartar_so_com_erro(auth: TestClient):
    ok, ruim = enviar(auth, ("01.xml", xml(0)), ("10.xml", b"x"))
    assert auth.post(f"/api/notas/{ok['nota_id']}/descartar").status_code == 409
    assert auth.post(f"/api/notas/{ruim['nota_id']}/descartar").status_code == 204
    assert auth.get("/api/notas").json()["total"] == 1
