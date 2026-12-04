"""Exportar listas como planilha (CSV que abre direto no Excel em português).

Separador ";", números com vírgula e a marca UTF-8 no começo para o Excel mostrar os acentos."""

import csv
import io
from collections.abc import Iterable
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from fastapi import Response


def _celula(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "Sim" if v else "Não"
    if isinstance(v, datetime):
        return v.strftime("%d/%m/%Y %H:%M")
    if isinstance(v, date):
        return v.strftime("%d/%m/%Y")
    if isinstance(v, Decimal | float):
        return f"{Decimal(str(v)).normalize():f}".replace(".", ",")
    return str(v)


def reais(centavos: int | None) -> str:
    return "" if centavos is None else f"{centavos / 100:.2f}".replace(".", ",")


def resposta(nome_arquivo: str, cabecalho: list[str], linhas: Iterable[Iterable[Any]]) -> Response:
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";", lineterminator="\r\n")
    escritor.writerow(cabecalho)
    for linha in linhas:
        escritor.writerow([_celula(v) for v in linha])
    return Response(
        content="﻿" + saida.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nome_arquivo}"'},
    )


def todas_as_paginas(buscar, por_pagina: int = 100) -> list:
    """Chama uma rota de lista página por página e junta tudo (a planilha leva a lista inteira, com os filtros)."""
    itens: list = []
    pagina = 1
    while True:
        p = buscar(pagina=pagina, por_pagina=por_pagina)
        itens.extend(p.itens)
        if pagina * por_pagina >= p.total or not p.itens:
            return itens
        pagina += 1
