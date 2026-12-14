from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.models.enums import MargemUsada, ModoEntradaEstoque
from app.schemas.comum import Centavos, CustoJson, Percentual, Qtd
from app.schemas.nota import ParcelaSaida
from app.servicos.restrita import MarcaRestrita
from app.servicos.analise import CasadoPor, Decisao
from app.servicos.preco import EstadoItem


class ProdutoCasado(BaseModel):
    id: int
    nome: str
    categoria_id: int
    categoria_nome: str
    unidade_venda: str
    preco_atual: int
    estoque_atual: Qtd
    preco_travado: bool
    margem_individual: Percentual | None


class ProdutoParecido(BaseModel):
    id: int
    nome: str


class ItemAnaliseSaida(BaseModel):
    item_id: int
    n_item: int
    x_prod: str
    c_prod: str
    c_ean: str | None
    # Código de barras da unidade avulsa tirado da nota (cEANTrib ou DUN-14), quando o item é caixa/display.
    codigo_unidade: str | None = None
    # Quantas unidades avulsas vêm em 1 unidade da nota, pela própria nota (qTrib ÷ qCom).
    fator_nota: CustoJson | None = None
    ncm: str | None
    u_com: str
    q_com: Qtd
    v_un_com: CustoJson
    produto: ProdutoCasado | None
    casado_por: CasadoPor | None
    fator: CustoJson
    custo_unitario: CustoJson
    custo_manual: bool = False  # o custo foi digitado na revisão, não veio de vUnCom ÷ fator
    quantidade_estoque: Qtd  # qCom × fator
    estado: EstadoItem
    margem_usada: MargemUsada | None
    margem_percentual: Percentual | None
    preco_calculado: int | None
    preco_sugerido: int | None
    preco_proposto: int | None
    preco_manual: int | None
    final: int | None
    restrita: bool
    restrita_motivo: str | None
    decisao: Decisao | None
    parecidos: list[ProdutoParecido] = []  # item novo: produtos do catálogo com nome parecido
    reducao_confirmada: bool


class Contadores(BaseModel):
    exibidos: int
    ocultos: int
    novos: int
    aumentos: int
    reducoes: int
    sem_mudanca: int
    travados: int
    propostas: int  # novos + preços alterados (Itens-8)


class AnaliseSaida(BaseModel):
    nota_id: int
    estado_nota: str
    margem_global: Percentual
    margem_nota: Percentual | None
    arredondar_precos: bool
    mostrar_restritos: bool
    itens: list[ItemAnaliseSaida]
    ocultos: list[ItemAnaliseSaida]  # vazio se a opção de C8 estiver desligada
    contadores: Contadores


class AcaoPreco(BaseModel):
    """N8: "Editar preço manualmente", "Terminar em…" e "Restaurar sugestão"."""

    acao: Literal["MANUAL", "TERMINAR_EM", "RESTAURAR"]
    preco: Annotated[Centavos, Field(gt=0)] | None = None
    final: Literal[99, 90, 50, 0] | None = None


class MargemNota(BaseModel):
    """"30% ✎" da etapa 3: vale só para esta nota; opcionalmente vira a global."""

    percentual: Percentual | None
    salvar_como_padrao: bool = False



# --- Etapa 3 (encontro 6) ---


class CadastroRapido(BaseModel):
    """N2, aba "Cadastrar novo". Não grava no catálogo: fica no rascunho até aplicar."""

    nome: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=120)] | None = None
    categoria_id: int | None = None
    unidade_venda: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=6)] | None = None
    codigo_barras: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{8,14}$")] | None = None
    estoque_minimo: Annotated[Qtd, Field(ge=0)] | None = None


class EntradaItem(BaseModel):
    """Modo "por item" (3.6): interruptor e quantidade editável."""

    entrar: bool = True
    quantidade: Annotated[Qtd, Field(gt=0)] | None = None


class EscolhaItem(BaseModel):
    """PUT da escolha de um item na etapa 3. Só os campos enviados mudam."""

    decisao: Decisao | None = None
    vincular_produto_id: int | None = None
    fator: Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=4)] | None = None
    # Custo por unidade de venda digitado à mão (ex.: com frete); vence vUnCom ÷ fator. null volta ao da nota.
    custo_manual: Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=4)] | None = None
    atualizar_preco: bool | None = None  # item vinculado: também atualizar o preço?
    cadastro: CadastroRapido | None = None
    restrita_marca: MarcaRestrita | None = None
    reducao_confirmada: bool | None = None
    estoque: EntradaItem | None = None


class NovaParcela(BaseModel):
    """Dec-4: "Adicionar parcela" quando a nota não trouxe duplicatas."""

    vencimento: date
    valor: Annotated[Centavos, Field(gt=0)]
    numero: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None


class Confirmacao(BaseModel):
    """3.10: o checkbox "Autorizo" é a confirmação."""

    autorizado: bool


class Selecao(BaseModel):
    """Cartão "Sua seleção" (Dec-8)."""

    cadastros: int
    vinculos: int
    precos: int
    reducoes: int
    entradas: int
    alteracoes: int
    pendencias: list[str]
    pode_aplicar: bool


class ItemDecisaoSaida(ItemAnaliseSaida):
    cadastro: dict[str, Any] | None
    vincular_produto_id: int | None
    atualizar_preco: bool
    entrada: Qtd | None  # o que vai entrar no estoque (None = nada)
    estoque_entrar: bool
    pendencia: str | None


class DecisaoSaida(BaseModel):
    nota_id: int
    estado_nota: str
    margem_global: Percentual
    margem_nota: Percentual | None
    arredondar_precos: bool
    modo_entrada_estoque: ModoEntradaEstoque
    estoque_minimo_padrao: Qtd
    itens: list[ItemDecisaoSaida]  # todos, inclusive os restritos (marcados)
    parcelas: list[ParcelaSaida]
    selecao: Selecao
    rascunho_salvo_em: datetime | None


class Aplicado(BaseModel):
    nota_id: int
    estado: str
    cadastros: int
    vinculos: int
    precos: int
    reducoes: int
    entradas: int
