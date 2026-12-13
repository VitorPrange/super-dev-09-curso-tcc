"""Modelos Pydantic de entrada e saída da API."""

from decimal import Decimal
from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer, StringConstraints

from app.models.enums import DocumentoVenda, ModoEntradaEstoque

# Percentual vai no JSON como número (30.0), não como texto ("30.00").
Percentual = Annotated[
    Decimal,
    Field(ge=0, le=999, max_digits=5, decimal_places=2),
    PlainSerializer(float, return_type=float, when_used="json"),
]
# Quantidade de estoque (aceita kg, litro): número no JSON, Decimal por dentro.
Qtd = Annotated[
    Decimal,
    Field(max_digits=12, decimal_places=3),
    PlainSerializer(float, return_type=float, when_used="json"),
]
QtdPositiva = Annotated[Qtd, Field(gt=0)]
# Custo do XML tem mais casas que centavos: vai como número no JSON.
CustoJson = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]
Centavos = Annotated[int, Field(ge=0, le=2_000_000_000)]

TextoCurto = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
NomeCategoria = Annotated[
    str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=60)
]
Cnpj = Annotated[str, StringConstraints(pattern=r"^\d{14}$")]
Cep = Annotated[str, StringConstraints(pattern=r"^\d{8}$")]
Texto10 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=10)]
Texto60 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)]


class DoBanco(BaseModel):
    model_config = ConfigDict(from_attributes=True)


T = TypeVar("T")


class Pagina(BaseModel, Generic[T]):
    itens: list[T]
    total: int
    pagina: int
    por_pagina: int


# --- Login ---


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UsuarioSaida(DoBanco):
    id: int
    usuario: str
    nome: str
    email: str | None


class TrocarSenha(BaseModel):
    senha_atual: str
    senha_nova: Annotated[str, StringConstraints(min_length=8, max_length=128)]


# --- Configurações ---


class ConfigPrecos(DoBanco):
    """C2, aba "Margem e arredondamento"."""

    margem_global: Percentual
    arredondar_precos: bool


class ConfigEstoque(DoBanco):
    """C4 — Estoque e vendas."""

    modo_entrada_estoque: ModoEntradaEstoque
    permitir_saldo_negativo: bool
    pedir_forma_pagamento: bool
    estoque_minimo_padrao: Annotated[Qtd, Field(ge=0)]
    quantidade_inteira: bool = False
    documento_venda: DocumentoVenda


class ConfigLoja(DoBanco):
    """C1. CNPJ e CEP só com os dígitos."""

    nome_loja: TextoCurto
    cnpj_loja: Cnpj | None = None
    contato_loja: TextoCurto | None = None
    cep_loja: Cep | None = None
    rua_loja: Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)] | None = None
    numero_loja: Texto10 | None = None
    complemento_loja: Texto60 | None = None
    bairro_loja: Texto60 | None = None
    cidade_loja: Texto60 | None = None
    uf_loja: Annotated[str, BeforeValidator(lambda v: v.strip().upper() if isinstance(v, str) else v), StringConstraints(pattern=r"^(AC|AL|AP|AM|BA|CE|DF|ES|GO|MA|MT|MS|MG|PA|PB|PR|PE|PI|RJ|RN|RS|RO|RR|SC|SP|SE|TO)$")] | None = None


# --- Categorias ---


class CategoriaEntrada(BaseModel):
    nome: NomeCategoria


class CategoriaAlteracao(BaseModel):
    """Renomear e/ou ativar/desativar. Campo ausente não muda."""

    nome: NomeCategoria | None = None
    ativa: bool | None = None


class CategoriaSaida(DoBanco):
    id: int
    nome: str
    ativa: bool
    qtd_produtos: int = 0
