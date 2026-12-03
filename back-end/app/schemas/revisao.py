from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.models.enums import MargemUsada
from app.schemas.comum import Centavos, CustoJson, Percentual, Qtd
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


class ItemAnaliseSaida(BaseModel):
    item_id: int
    n_item: int
    x_prod: str
    c_prod: str
    c_ean: str | None
    ncm: str | None
    u_com: str
    q_com: Qtd
    v_un_com: CustoJson
    produto: ProdutoCasado | None
    casado_por: CasadoPor | None
    fator: CustoJson
    custo_unitario: CustoJson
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

