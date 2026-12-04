from datetime import date, datetime

from pydantic import BaseModel

from app.models.enums import ErroNota, EstadoNota, Manifestacao, OrigemNota, SituacaoParcela
from app.schemas.comum import CustoJson, DoBanco, Qtd
from app.servicos.importacao import StatusImportacao


class ResultadoImportacao(BaseModel):
    arquivo: str
    status: StatusImportacao
    nota_id: int | None
    mensagem: str
    aviso: str | None = None
    duplicada_de_id: int | None = None


class NotaLinha(BaseModel):
    """Linha da lista de notas (Notificações)."""

    id: int
    chave: str | None
    numero: str | None
    serie: str | None
    fornecedor_id: int | None
    fornecedor_nome: str | None
    valor_total: int | None
    emitida_em: datetime | None
    recebida_em: datetime
    origem: OrigemNota
    estado: EstadoNota
    manifestacao: Manifestacao
    qtd_itens: int
    aberta: bool
    aviso: str | None
    erro_codigo: ErroNota | None
    erro_detalhe: str | None
    cancelada_em: datetime | None = None  # o fornecedor cancelou a nota no site do governo


class ItemNotaSaida(DoBanco):
    id: int
    n_item: int
    c_prod: str
    c_ean: str | None
    x_prod: str
    ncm: str | None
    cfop: str | None
    u_com: str
    q_com: Qtd
    v_un_com: CustoJson
    v_prod: int
    v_frete: int | None
    v_seg: int | None
    v_desc: int | None
    produto_id: int | None


class ParcelaSaida(DoBanco):
    id: int
    nota_id: int | None
    numero: str | None
    descricao: str | None
    vencimento: date
    valor: int
    situacao: SituacaoParcela
    paga_em: date | None
    valor_pago: int | None
    forma_pagamento: str | None
    do_xml: bool = False


class NotaDetalhe(NotaLinha):
    emitente_documento: str | None
    destinatario_documento: str | None
    autorizada_em: datetime | None
    protocolo: str | None
    valor_produtos: int | None
    arquivo_nome: str | None
    duplicada_de_id: int | None
    margem_nota: CustoJson | None
    ciencia_em: datetime | None
    decidida_em: datetime | None
    etiquetas_concluidas_em: datetime | None
    itens: list[ItemNotaSaida]
    parcelas: list[ParcelaSaida]


class ResumoNotas(BaseModel):
    """Cartões do topo e chips de estado."""

    por_estado: dict[EstadoNota, int]
    pendentes: int  # aguardando ciência + aprovação + rascunho
    nao_abertas: int
    manifestacao_pendente: int
