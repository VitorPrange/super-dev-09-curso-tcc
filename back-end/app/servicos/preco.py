"""Motor de preço (mapa 3.1 a 3.4). Funções puras, em centavos inteiros."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from app.models.enums import MargemUsada

FINAIS = (99, 90, 50, 0)


class EstadoItem(StrEnum):
    """Classificação do item da nota (3.4)."""

    NOVO = "NOVO"
    TRAVADO = "TRAVADO"
    SEM_MUDANCA = "SEM_MUDANCA"
    AUMENTO = "AUMENTO"
    REDUCAO = "REDUCAO"


def arredondar(preco: int) -> int:
    """3.3: ,00 fica; 01–49 → ,50; 50–89 → ,90; 90–99 → ,99. Nunca troca o real."""
    c = preco % 100
    base = preco - c
    if c == 0:
        return preco
    if c < 50:
        return base + 50
    if c < 90:
        return base + 90
    return base + 99


def terminar_em(preco: int, final: int) -> int:
    """Menu "Terminar em": o primeiro preço igual ou acima do calculado que termina nos centavos escolhidos.
    Nunca baixa o preço: 109,85 terminar em ,50 → 110,50."""
    if final not in FINAIS:
        raise ValueError(f"Final deve ser um de {FINAIS}")
    resultado = preco - preco % 100 + final
    return resultado if resultado >= preco else resultado + 100


def custo_unitario(v_un_com: Decimal, fator: Decimal) -> Decimal:
    """3.2: custo = vUnCom ÷ fator (padrão 1). Frete, impostos e desconto ficam fora (D6)."""
    if fator <= 0:
        raise ValueError("Fator de conversão deve ser maior que zero")
    return v_un_com / fator


def preco_pela_margem(custo: Decimal, percentual: Decimal) -> int:
    """preço = custo × (1 + P/100), em centavos, meio centavo para cima."""
    reais = custo * (1 + percentual / 100)
    return int((reais * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class Sugestao:
    estado: EstadoItem
    preco_calculado: int | None  # antes do arredondamento
    preco_sugerido: int | None  # com arredondamento, se ligado; None se travado
    preco_proposto: int | None  # manual > terminar em > sugerido
    margem_usada: MargemUsada | None
    margem_percentual: Decimal | None


def decidir(
    *,
    custo: Decimal,
    preco_atual: int | None,
    travado: bool,
    margem_individual: Decimal | None,
    margem_nota: Decimal | None,
    margem_global: Decimal,
    arredondar_ligado: bool,
    preco_manual: int | None = None,
    final: int | None = None,
) -> Sugestao:
    """Precedência 3.1: travado > margem individual > margem da nota > global.
    `preco_atual` None = produto novo. O estado compara o preço proposto com o atual."""
    if travado and preco_atual is not None:
        proposto = preco_manual
        estado = EstadoItem.TRAVADO
        if proposto is not None and proposto != preco_atual:
            estado = EstadoItem.AUMENTO if proposto > preco_atual else EstadoItem.REDUCAO
        return Sugestao(estado, None, None, proposto, None, None)

    if margem_individual is not None and preco_atual is not None:
        usada, pct = MargemUsada.INDIVIDUAL, margem_individual
    elif margem_nota is not None:
        usada, pct = MargemUsada.NOTA, margem_nota
    else:
        usada, pct = MargemUsada.GLOBAL, margem_global

    calculado = preco_pela_margem(custo, pct)
    sugerido = arredondar(calculado) if arredondar_ligado else calculado
    if preco_manual is not None:
        proposto = preco_manual
    elif final is not None:
        proposto = terminar_em(calculado, final)
    else:
        proposto = sugerido

    if preco_atual is None:
        estado = EstadoItem.NOVO
    elif proposto == preco_atual:
        estado = EstadoItem.SEM_MUDANCA
    elif proposto > preco_atual:
        estado = EstadoItem.AUMENTO
    else:
        estado = EstadoItem.REDUCAO
    return Sugestao(estado, calculado, sugerido, proposto, usada, pct)
