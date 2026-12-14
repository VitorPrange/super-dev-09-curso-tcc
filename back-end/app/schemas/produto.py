from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.models.enums import MargemUsada, OrigemPreco, TipoMovimento
from app.schemas.comum import Centavos, CustoJson, DoBanco, Percentual, Qtd
from app.servicos.restrita import MarcaRestrita

Nome = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=120)]
CodigoBarras = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{8,14}$")]
# A etiqueta da balança só tem 4 dígitos para o produto.
CodigoBalanca = Annotated[int, Field(ge=1, le=9999)]
Ncm = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{8}$")]
Unidade = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=6)]
QtdNaoNegativa = Annotated[Qtd, Field(ge=0)]


class SituacaoEstoque(StrEnum):
    NORMAL = "NORMAL"
    BAIXO = "BAIXO"  # 0 < saldo ≤ mínimo
    SEM = "SEM"  # saldo ≤ 0


def situacao_estoque(saldo: Decimal, minimo: Decimal) -> SituacaoEstoque:
    if saldo <= 0:
        return SituacaoEstoque.SEM
    if saldo <= minimo:
        return SituacaoEstoque.BAIXO
    return SituacaoEstoque.NORMAL


class CategoriaResumo(DoBanco):
    id: int
    nome: str


class ProdutoBase(BaseModel):
    nome: Nome
    categoria_id: int
    unidade_venda: Unidade = "UN"
    preco_venda: Centavos
    estoque_minimo: QtdNaoNegativa = Decimal("0")
    codigo_barras: CodigoBarras | None = None
    codigo_balanca: CodigoBalanca | None = None
    ncm: Ncm | None = None
    restrita_marca: MarcaRestrita = MarcaRestrita.AUTO
    preco_travado: bool = False
    margem_individual: Percentual | None = None
    observacoes: Annotated[str, StringConstraints(max_length=2000)] | None = None


class ProdutoEntrada(ProdutoBase):
    """P3, cadastro. O estoque inicial gera a movimentação "Saldo inicial"."""

    estoque_inicial: QtdNaoNegativa = Decimal("0")


class ProdutoAlteracao(ProdutoBase):
    """P3, edição. O estoque não muda aqui (usar ajuste, P5)."""


class ProdutoLinha(BaseModel):
    """Linha da P1."""

    id: int
    nome: str
    categoria: CategoriaResumo
    unidade_venda: str
    estoque_atual: Qtd
    estoque_minimo: Qtd
    preco_venda: int
    ultimo_custo: CustoJson | None
    codigo_barras: str | None
    atualizado_em: datetime
    situacao_estoque: SituacaoEstoque
    preco_travado: bool
    margem_individual: Percentual | None
    restrita: bool
    ativo: bool


class ProdutoLido(ProdutoLinha):
    """Resposta do leitor (P7): o produto e quanto somar na venda."""

    quantidade: Qtd = Decimal("1")  # na etiqueta da balança, o peso


class MovimentoSaida(DoBanco):
    id: int
    tipo: TipoMovimento
    quantidade: Qtd
    saldo_apos: Qtd
    motivo: str | None
    observacao: str | None
    nota_id: int | None
    venda_id: int | None
    em: datetime


class PrecoHistoricoSaida(DoBanco):
    id: int
    preco_anterior: int | None
    preco_novo: int
    custo: CustoJson | None
    margem_usada: MargemUsada | None
    margem_percentual: Percentual | None
    origem: OrigemPreco
    nota_id: int | None
    usuario_id: int | None
    em: datetime


class VinculoSaida(BaseModel):
    id: int
    fornecedor_id: int
    fornecedor_nome: str
    codigo_fornecedor: str
    fator_conversao: CustoJson
    ultimo_custo: CustoJson | None


class ProdutoDetalhe(ProdutoLinha):
    """P2: abas Geral, Estoque, Preços e Fornecedores numa resposta só."""

    codigo_balanca: int | None
    ncm: str | None
    observacoes: str | None
    restrita_marca: MarcaRestrita
    restrita_motivo: str | None
    criado_em: datetime
    movimentos: list[MovimentoSaida]  # últimas 10
    saidas_30_dias: Qtd  # venda + saída manual + perda − estornos, últimos 30 dias
    historico_precos: list[PrecoHistoricoSaida]
    fornecedores: list[VinculoSaida]


# --- C2, abas 2 e 3 ---


class TravarEntrada(BaseModel):
    produto_id: int


class TravadoSaida(BaseModel):
    produto_id: int
    produto_nome: str
    preco: int
    travado_em: datetime


class MargemEntrada(BaseModel):
    produto_id: int
    percentual: Percentual


class MargemValor(BaseModel):
    percentual: Percentual


class MargemSaida(BaseModel):
    produto_id: int
    produto_nome: str
    percentual: Percentual
    preco_atual: int
    definida_em: datetime
