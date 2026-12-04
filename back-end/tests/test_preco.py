"""Casos da seção 7 do mapa de telas."""

from decimal import Decimal

import pytest

from app.models.enums import MargemUsada
from app.servicos.preco import (
    EstadoItem,
    arredondar,
    custo_unitario,
    decidir,
    preco_pela_margem,
    terminar_em,
)


@pytest.mark.parametrize(
    ("entrada", "saida"),
    [
        (1900, 1900), (1932, 1950), (1949, 1950), (1950, 1990), (1989, 1990),
        (1990, 1999), (1999, 1999), (10400, 10400), (7800, 7800), (9750, 9790), (1, 50),
    ],
)
def test_arredondamento(entrada: int, saida: int):
    assert arredondar(entrada) == saida


@pytest.mark.parametrize(
    ("preco", "final", "saida"),
    [(10437, 99, 10499), (10437, 90, 10490), (10437, 50, 10450), (10437, 0, 10500), (10480, 50, 10550), (10400, 0, 10400)],
)
def test_terminar_em(preco: int, final: int, saida: int):
    assert terminar_em(preco, final) == saida


def test_terminar_em_final_invalido():
    with pytest.raises(ValueError):
        terminar_em(10437, 75)


def test_custo_e_margem():
    assert custo_unitario(Decimal("180"), Decimal("12")) == Decimal("15")
    assert preco_pela_margem(Decimal("80"), Decimal("30")) == 10400
    assert preco_pela_margem(Decimal("75"), Decimal("30")) == 9750
    assert preco_pela_margem(Decimal("14.8615"), Decimal("30")) == 1932  # 19,31995 → 19,32
    with pytest.raises(ValueError):
        custo_unitario(Decimal("1"), Decimal("0"))


BASE = dict(margem_individual=None, margem_nota=None, margem_global=Decimal("30"), arredondar_ligado=False, travado=False)


def test_novo_usa_global_ou_da_nota():
    s = decidir(custo=Decimal("80"), preco_atual=None, **BASE)
    assert (s.estado, s.preco_sugerido, s.margem_usada) == (EstadoItem.NOVO, 10400, MargemUsada.GLOBAL)
    s = decidir(custo=Decimal("80"), preco_atual=None, **BASE | {"margem_nota": Decimal("50")})
    assert (s.preco_sugerido, s.margem_usada) == (12000, MargemUsada.NOTA)


def test_novo_ignora_margem_individual():
    """Produto novo não está na lista de margens individuais."""
    s = decidir(custo=Decimal("80"), preco_atual=None, **BASE | {"margem_individual": Decimal("40")})
    assert s.margem_usada is MargemUsada.GLOBAL


def test_precedencia_individual_vence_nota_e_global():
    s = decidir(custo=Decimal("80"), preco_atual=10000, **BASE | {"margem_individual": Decimal("40"), "margem_nota": Decimal("50")})
    assert (s.preco_sugerido, s.margem_usada, s.estado) == (11200, MargemUsada.INDIVIDUAL, EstadoItem.AUMENTO)


def test_travado_nao_sugere():
    s = decidir(custo=Decimal("80"), preco_atual=9800, **BASE | {"travado": True, "margem_individual": Decimal("40")})
    assert (s.estado, s.preco_sugerido, s.preco_proposto) == (EstadoItem.TRAVADO, None, None)


def test_travado_com_preco_manual():
    s = decidir(custo=Decimal("80"), preco_atual=9800, preco_manual=9000, **BASE | {"travado": True})
    assert (s.estado, s.preco_proposto) == (EstadoItem.REDUCAO, 9000)


def test_sem_mudanca_aumento_reducao():
    assert decidir(custo=Decimal("80"), preco_atual=10400, **BASE).estado is EstadoItem.SEM_MUDANCA
    assert decidir(custo=Decimal("80"), preco_atual=9800, **BASE).estado is EstadoItem.AUMENTO
    assert decidir(custo=Decimal("80"), preco_atual=11000, **BASE).estado is EstadoItem.REDUCAO


def test_arredondamento_entra_na_comparacao():
    s = decidir(custo=Decimal("75"), preco_atual=9790, **BASE | {"arredondar_ligado": True})
    assert (s.preco_calculado, s.preco_sugerido, s.estado) == (9750, 9790, EstadoItem.SEM_MUDANCA)


def test_manual_e_terminar_em_nao_passam_pelo_arredondamento():
    s = decidir(custo=Decimal("80.29"), preco_atual=None, preco_manual=10433, **BASE | {"arredondar_ligado": True})
    assert s.preco_proposto == 10433
    s = decidir(custo=Decimal("80.29"), preco_atual=None, final=0, **BASE | {"arredondar_ligado": True})
    assert (s.preco_calculado, s.preco_sugerido, s.preco_proposto) == (10438, 10450, 10500)
