"""Código de barras da unidade avulsa e fator de conversão, lidos do próprio item da nota.

Quando o fornecedor vende em caixa ou display ("WHISKAS ATUM 20X85G"), o cEAN da nota é o código
da embalagem, e o PDV precisa do código do sachê. A NF-e costuma trazer esse código em dois lugares:

1. cEANTrib + uTrib/qTrib: a unidade tributável muitas vezes é a unidade avulsa
   (cEAN = display, uCom = DP, qCom = 1; cEANTrib = sachê, uTrib = UN, qTrib = 20).
   O fator sai de qTrib ÷ qCom.
2. GTIN-14 (DUN-14): o código de caixa fechada com um só produto é
   indicador (1 a 8) + 12 primeiros dígitos do EAN-13 da unidade + dígito verificador.
   Tirando o indicador e recalculando o dígito, volta o EAN-13 da unidade.

Quando a nota não traz nenhum dos dois (código da caixa nos dois campos, "SEM GTIN"), não há
como saber o código da unidade só pela nota.
"""

from decimal import Decimal
from typing import Protocol

# Unidades tributáveis que já são a unidade avulsa (KG, L etc. ficam de fora: 25 KG não são 25 sacos).
UNIDADES_AVULSAS = {"UN", "UND", "UNID", "UNIDADE", "PC", "PÇ", "PCA", "PECA", "PEÇA"}


class ItemComCodigos(Protocol):
    c_ean: str | None
    c_ean_trib: str | None
    u_trib: str | None
    q_com: Decimal
    q_trib: Decimal | None


def digito_verificador(corpo: str) -> int:
    """GS1: da direita para a esquerda, pesos 3, 1, 3, 1…"""
    soma = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(corpo)))
    return (10 - soma % 10) % 10


def valido(gtin: str | None) -> bool:
    return bool(gtin) and gtin.isdigit() and len(gtin) in (8, 12, 13, 14) and \
        digito_verificador(gtin[:-1]) == int(gtin[-1])


def _normalizar(gtin: str) -> str:
    """GTIN-14 com indicador 0 é o próprio EAN-13 com zero na frente: o leitor lê os 13."""
    return gtin[1:] if len(gtin) == 14 and gtin[0] == "0" else gtin


def unidade_da_caixa(gtin: str | None) -> str | None:
    """DUN-14 de caixa com um só produto (indicador 1 a 8) → EAN-13 da unidade. Senão, None."""
    if not valido(gtin) or len(gtin) != 14 or gtin[0] not in "12345678":  # type: ignore[arg-type]
        return None
    corpo = gtin[1:13]  # type: ignore[index]
    return corpo + str(digito_verificador(corpo))


def fator_da_nota(item: ItemComCodigos) -> Decimal | None:
    """qTrib ÷ qCom, quando a unidade tributável é a avulsa e a conta dá um inteiro maior que 1."""
    if not item.q_trib or not item.q_com or (item.u_trib or "").strip().upper() not in UNIDADES_AVULSAS:
        return None
    fator = item.q_trib / item.q_com
    if fator != fator.to_integral_value() or not 2 <= fator <= 1000:
        return None
    return fator.to_integral_value()


def codigo_da_unidade(item: ItemComCodigos) -> str | None:
    """Código de barras da unidade avulsa, se a nota permitir descobrir; senão, None."""
    trib = item.c_ean_trib
    if trib and trib != item.c_ean and fator_da_nota(item) is not None:
        return unidade_da_caixa(trib) or _normalizar(trib)
    for gtin in (item.c_ean, trib):
        derivado = unidade_da_caixa(gtin)
        if derivado:
            return derivado
    return None
