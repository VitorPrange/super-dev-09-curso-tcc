"""Etiqueta de peso da balança (Toledo, carregada pelo MGV6).

É um EAN-13 de uso interno: 2 + código do produto na balança (4 dígitos) + preço total em
centavos (7 dígitos) + dígito verificador. O valor é o PREÇO da etiqueta, não o peso: o peso sai
de preço total ÷ preço por quilo. Conferido em 435 leituras do caixa anterior (ago a out/2026).
"""

import re
from decimal import ROUND_HALF_UP, Decimal
from typing import NamedTuple

from app.servicos import gtin
from app.servicos.estoque import UNIDADES_FRACIONADAS

MILESIMO = Decimal("0.001")


class Etiqueta(NamedTuple):
    codigo: int  # produto.codigo_balanca
    total: int  # centavos


def ler(codigo: str) -> Etiqueta | None:
    """None quando não é etiqueta da balança (outro formato ou dígito verificador errado)."""
    if not re.fullmatch(r"2[0-9]{12}", codigo) or not gtin.valido(codigo):
        return None
    return Etiqueta(codigo=int(codigo[1:5]), total=int(codigo[5:12]))


def quantidade(total: int, preco: int, unidade: str) -> Decimal | None:
    """Quanto a etiqueta leva, pelo preço atual do produto. None quando a conta não fecha.

    A granel (KG): 3 casas, como a balança. Por unidade: só se o total for um múltiplo exato do preço.
    """
    if total <= 0 or preco <= 0:
        return None
    if unidade.upper() not in UNIDADES_FRACIONADAS:
        return Decimal(total // preco) if total % preco == 0 else None
    qtd = (Decimal(total) / preco).quantize(MILESIMO, rounding=ROUND_HALF_UP)
    return qtd if qtd > 0 else None
