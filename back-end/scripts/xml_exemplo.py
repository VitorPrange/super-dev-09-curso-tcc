"""XMLs de NF-e de exemplo (fictícios) para testes e para a demonstração.

Uso: python -m scripts.xml_exemplo   → grava os 10 arquivos em back-end/exemplos/xml/

Fornecedores, CNPJs e chaves são inventados (os dígitos verificadores são
calculados só para a chave e o CNPJ passarem na validação). Nenhuma nota tem
valor fiscal. Os produtos batem com o catálogo de `scripts/seed_demo.py`.
"""

from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from app.config import BACKEND_DIR

PASTA = BACKEND_DIR / "exemplos" / "xml"


def _dv_mod11(numeros: str, pesos: list[int]) -> int:
    soma = sum(int(n) * p for n, p in zip(numeros, pesos, strict=True))
    resto = soma % 11
    return 0 if resto < 2 else 11 - resto


def cnpj(base12: str) -> str:
    d1 = _dv_mod11(base12, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    d2 = _dv_mod11(base12 + str(d1), [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return f"{base12}{d1}{d2}"


def chave(cnpj_emit: str, numero: int, serie: int = 1, aamm: str = "2611", cuf: str = "41") -> str:
    """cUF + AAMM + CNPJ + mod + série + nNF + tpEmis + cNF + DV (módulo 11, pesos 2..9)."""
    sem_dv = f"{cuf}{aamm}{cnpj_emit}55{serie:03d}{numero:09d}1{numero * 7 % 10**8:08d}"
    soma = sum(int(d) * (2 + i % 8) for i, d in enumerate(reversed(sem_dv)))
    dv = 0 if soma % 11 < 2 else 11 - soma % 11
    return sem_dv + str(dv)


LOJA_CNPJ = cnpj("123456780001")
FORNECEDOR_A = (cnpj("112223330001"), "AGRO DISTRIBUIDORA EXEMPLO LTDA")
FORNECEDOR_B = (cnpj("445556660001"), "NUTRICAO ANIMAL MODELO S.A.")


@dataclass
class Item:
    c_prod: str
    x_prod: str
    q_com: str
    v_un_com: str
    c_ean: str = "SEM GTIN"
    ncm: str = "23099010"
    u_com: str = "UN"
    cfop: str = "5102"


@dataclass
class Exemplo:
    arquivo: str
    numero: int
    emitente: tuple[str, str]
    itens: list[Item]
    duplicatas: list[tuple[str, str, str]] = field(default_factory=list)  # nDup, dVenc, vDup
    dest: str = LOJA_CNPJ

    @property
    def chave(self) -> str:
        return chave(self.emitente[0], self.numero)


def _fmt(valor: Decimal, casas: int) -> str:
    return f"{valor:.{casas}f}"


def montar(ex: Exemplo) -> str:
    dets, total = [], Decimal("0")
    for i, it in enumerate(ex.itens, start=1):
        v_prod = (Decimal(it.q_com) * Decimal(it.v_un_com)).quantize(Decimal("0.01"))
        total += v_prod
        dets.append(
            f"""    <det nItem="{i}">
      <prod>
        <cProd>{it.c_prod}</cProd><cEAN>{it.c_ean}</cEAN><xProd>{it.x_prod}</xProd>
        <NCM>{it.ncm}</NCM><CFOP>{it.cfop}</CFOP><uCom>{it.u_com}</uCom>
        <qCom>{_fmt(Decimal(it.q_com), 4)}</qCom><vUnCom>{_fmt(Decimal(it.v_un_com), 10)}</vUnCom>
        <vProd>{_fmt(v_prod, 2)}</vProd><cEANTrib>{it.c_ean}</cEANTrib><uTrib>{it.u_com}</uTrib>
        <qTrib>{_fmt(Decimal(it.q_com), 4)}</qTrib><vUnTrib>{_fmt(Decimal(it.v_un_com), 10)}</vUnTrib>
        <indTot>1</indTot>
      </prod>
    </det>"""
        )
    cobr = ""
    if ex.duplicatas:
        dups = "".join(
            f"<dup><nDup>{n}</nDup><dVenc>{d}</dVenc><vDup>{v}</vDup></dup>" for n, d, v in ex.duplicatas
        )
        cobr = f"\n    <cobr><fat><nFat>{ex.numero}</nFat><vOrig>{_fmt(total, 2)}</vOrig><vLiq>{_fmt(total, 2)}</vLiq></fat>{dups}</cobr>"
    det = "\n".join(dets)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">
 <NFe>
  <infNFe Id="NFe{ex.chave}" versao="4.00">
    <ide><cUF>41</cUF><natOp>VENDA</natOp><mod>55</mod><serie>1</serie><nNF>{ex.numero}</nNF>
      <dhEmi>2026-11-24T10:15:00-03:00</dhEmi><tpNF>1</tpNF><tpAmb>2</tpAmb></ide>
    <emit><CNPJ>{ex.emitente[0]}</CNPJ><xNome>{ex.emitente[1]}</xNome></emit>
    <dest><CNPJ>{ex.dest}</CNPJ><xNome>LOJA DE EXEMPLO</xNome></dest>
{det}
    <total><ICMSTot><vProd>{_fmt(total, 2)}</vProd><vNF>{_fmt(total, 2)}</vNF></ICMSTot></total>{cobr}
  </infNFe>
 </NFe>
 <protNFe versao="4.00"><infProt><tpAmb>2</tpAmb><chNFe>{ex.chave}</chNFe>
   <dhRecbto>2026-11-24T10:16:02-03:00</dhRecbto><nProt>141260000000{ex.numero % 1000:03d}</nProt><cStat>100</cStat></infProt></protNFe>
</nfeProc>
"""


# Catálogo da demonstração (scripts/seed_demo.py usa os mesmos códigos).
RACAO = Item("RB25", "RACAO BOVINA ENGORDA 25KG", "20", "80.00", c_ean="7891000100103")
FARELO = Item("FS10", "FARELO DE SOJA 10KG", "10", "40.00", c_ean="7891000100110")
MILHO = Item("MT25", "MILHO TRITURADO 25KG", "15", "60.00", c_ean="7891000100127")

EXEMPLOS = [
    Exemplo("01-um-item-novo.xml", 101, FORNECEDOR_A, [Item("SC01", "SEMENTE CAPIM BRAQUIARIA 1KG", "8", "20.00", c_ean="7891000100134", ncm="12093000")]),
    Exemplo("02-custo-maior.xml", 102, FORNECEDOR_A, [Item(RACAO.c_prod, RACAO.x_prod, "20", "84.50", RACAO.c_ean), Item(FARELO.c_prod, FARELO.x_prod, "10", "43.20", FARELO.c_ean)]),
    Exemplo("03-custo-menor.xml", 103, FORNECEDOR_A, [Item(MILHO.c_prod, MILHO.x_prod, "15", "52.00", MILHO.c_ean)]),
    Exemplo("04-com-parcelas.xml", 104, FORNECEDOR_B, [Item("NA-500", "SAL MINERAL BOVINO 25KG", "30", "95.00", ncm="23099090")],
            duplicatas=[("001", "2026-12-24", "950.00"), ("002", "2027-01-23", "950.00"), ("003", "2027-02-22", "950.00")]),
    Exemplo("05-a-vista-sem-cobranca.xml", 105, FORNECEDOR_B, [Item("NA-777", "RACAO GATO ADULTO 10KG", "6", "96.00", c_ean="7891000100141")]),
    Exemplo("06-sem-gtin.xml", 106, FORNECEDOR_A, [Item("GR-01", "GRANEL AVEIA KG", "50", "3.20", c_ean="SEM GTIN", u_com="KG"), Item("GR-02", "GRANEL ALPISTE KG", "25", "7.80", c_ean="")]),
    Exemplo("07-caixa-com-12.xml", 107, FORNECEDOR_B, [Item("VM-CX12", "VERMIFUGO PET CX C/12", "2", "180.00", c_ean="17891000100155", u_com="CX", ncm="30049099")]),
    Exemplo("08-ncm-restrito.xml", 108, FORNECEDOR_A, [Item("DF-01", "INSETICIDA AGRICOLA 1L", "4", "65.00", c_ean="7891000100165", ncm="38089199"), Item("FS10", FARELO.x_prod, "5", "40.00", FARELO.c_ean)]),
]


def gravar() -> list[Path]:
    PASTA.mkdir(parents=True, exist_ok=True)
    feitos = []
    for ex in EXEMPLOS:
        caminho = PASTA / ex.arquivo
        caminho.write_text(montar(ex), encoding="utf-8")
        feitos.append(caminho)
    # 09: a mesma nota do 01 (testa "chave já importada").
    dup = PASTA / "09-duplicada-do-01.xml"
    dup.write_text(montar(EXEMPLOS[0]), encoding="utf-8")
    # 10: não é XML.
    nao = PASTA / "10-nao-e-xml.xml"
    nao.write_text("Isto é um arquivo de texto com extensão .xml.\n", encoding="utf-8")
    return [*feitos, dup, nao]


if __name__ == "__main__":
    for c in gravar():
        print(c.relative_to(BACKEND_DIR))
