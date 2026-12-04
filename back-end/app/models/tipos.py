"""Tipos de coluna repetidos nos modelos.

Dinheiro de venda em centavos inteiros; custo e fatores em DECIMAL,
porque o vUnCom da NF-e tem mais casas que centavos. Nunca float.
"""

import enum
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from sqlalchemy import DateTime, Enum, Integer, Numeric, func
from sqlalchemy.orm import mapped_column

Centavos = Annotated[int, mapped_column(Integer)]
Percentual = Annotated[Decimal, mapped_column(Numeric(5, 2))]  # 30.00 = 30%
Custo = Annotated[Decimal, mapped_column(Numeric(14, 4))]
Fator = Annotated[Decimal, mapped_column(Numeric(12, 4))]
Quantidade = Annotated[Decimal, mapped_column(Numeric(12, 3))]  # aceita kg, litro…
CriadoEm = Annotated[
    datetime, mapped_column(DateTime, server_default=func.now(), nullable=False)
]
AtualizadoEm = Annotated[
    datetime,
    mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    ),
]


def enum_coluna(tipo: type[enum.Enum], tamanho: int = 20) -> Enum:
    """Enum guardado como VARCHAR com o nome, para não precisar de ALTER TABLE
    no MySQL a cada valor novo."""
    return Enum(tipo, native_enum=False, length=tamanho, validate_strings=True)
