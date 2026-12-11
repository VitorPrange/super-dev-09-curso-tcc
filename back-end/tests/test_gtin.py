"""Código de barras da unidade avulsa e fator tirados da própria nota (display "20X85G", caixa C/12)."""

from dataclasses import dataclass
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Produto
from app.servicos import gtin, nfe
from scripts.xml_exemplo import EXEMPLOS, montar
from tests.test_analise import catalogo  # noqa: F401  (fixture)
from tests.test_aplicar import decisao, escolher


@dataclass
class It:
    c_ean: str | None
    c_ean_trib: str | None = None
    u_trib: str | None = "UN"
    q_com: Decimal = Decimal("1")
    q_trib: Decimal | None = Decimal("1")


def test_digito_e_caixa():
    assert gtin.valido("7891000100134") and not gtin.valido("7891000100135")
    # DUN-14 = indicador + 12 dígitos do EAN-13 da unidade + novo dígito.
    assert gtin.unidade_da_caixa("17891000100155") == "7891000100158"
    assert gtin.unidade_da_caixa("07891000100134") is None  # indicador 0: não é caixa
    assert gtin.unidade_da_caixa("97891000100150") is None  # 9: peso variável
    assert gtin.unidade_da_caixa("17891000100156") is None  # dígito errado
    assert gtin.unidade_da_caixa("7891000100134") is None  # EAN-13 não tem unidade dentro


def test_fator_da_nota():
    assert gtin.fator_da_nota(It("1", q_com=Decimal("2"), q_trib=Decimal("40"))) == 20
    assert gtin.fator_da_nota(It("1", q_trib=Decimal("1"))) is None  # igual à comercial
    assert gtin.fator_da_nota(It("1", u_trib="KG", q_trib=Decimal("25"))) is None  # 25 KG não são 25 sacos
    assert gtin.fator_da_nota(It("1", q_com=Decimal("3"), q_trib=Decimal("10"))) is None  # não é inteiro


def test_codigo_da_unidade():
    display = It("7891000100196", "7891000100202", q_com=Decimal("2"), q_trib=Decimal("40"))
    assert gtin.codigo_da_unidade(display) == "7891000100202"
    assert gtin.codigo_da_unidade(It("17891000100155", "17891000100155")) == "7891000100158"
    # cEANTrib com zero na frente: o leitor lê o EAN-13.
    assert gtin.codigo_da_unidade(It("1", "07891000100202", q_trib=Decimal("20"))) == "7891000100202"
    # Nota sem informação: mesmo código nos dois campos, ou cEANTrib sem dizer quantas unidades.
    assert gtin.codigo_da_unidade(It("7891000100196", "7891000100196", q_trib=Decimal("20"))) is None
    assert gtin.codigo_da_unidade(It("7891000100196", "7891000100202")) is None
    assert gtin.codigo_da_unidade(It(None, None)) is None


def test_nfe_le_cean_trib():
    lida = nfe.ler(montar(EXEMPLOS[-1]).encode())
    assert lida.itens[0].c_ean == "7891000100196" and lida.itens[0].c_ean_trib == "7891000100202"


def test_display_cadastra_com_codigo_do_sache_e_vende(auth: TestClient, catalogo, db: Session):
    r = auth.post("/api/notas/importar", files=[("arquivos", ("n.xml", montar(EXEMPLOS[-1]).encode(), "text/xml"))])
    nota = r.json()[0]["nota_id"]
    item = decisao(auth, nota)["itens"][0]
    # A nota já diz: 2 displays × 20 sachês, R$ 19,00 o display → R$ 0,95 o sachê.
    assert item["fator_nota"] == 20 and item["fator"] == 20 and item["codigo_unidade"] == "7891000100202"
    assert item["custo_unitario"] == 0.95 and item["quantidade_estoque"] == 40

    # Cadastro sem digitar código de barras: vai o do sachê, não o do display.
    escolher(auth, nota, item["item_id"], cadastro={"categoria_id": catalogo["categoria"], "nome": "Sache atum 85g"})
    assert auth.post(f"/api/notas/{nota}/aplicar", json={"autorizado": True}).status_code == 200
    p = db.scalar(select(Produto).where(Produto.nome == "SACHE ATUM 85G"))
    assert p is not None and p.codigo_barras == "7891000100202" and p.estoque_atual == 40

    # Leitor da venda rápida acha o sachê; o código do display não é de produto nenhum.
    assert auth.get("/api/produtos/codigo/7891000100202").json()["id"] == p.id
    assert auth.get("/api/produtos/codigo/7891000100196").status_code == 404


def test_produto_avulso_ja_cadastrado_casa_pelo_codigo_da_unidade(auth: TestClient, catalogo, db: Session):
    p = Produto(
        nome="SACHE ATUM 85G", categoria_id=catalogo["categoria"], unidade_venda="UN", preco_venda=190,
        ultimo_custo=Decimal("1"), estoque_atual=Decimal("0"), estoque_minimo=Decimal("0"),
        codigo_barras="7891000100202", ativo=True,
    )
    db.add(p)
    db.commit()
    r = auth.post("/api/notas/importar", files=[("arquivos", ("n.xml", montar(EXEMPLOS[-1]).encode(), "text/xml"))])
    item = decisao(auth, r.json()[0]["nota_id"])["itens"][0]
    assert item["produto"]["id"] == p.id and item["casado_por"] == "EAN" and item["fator"] == 20
