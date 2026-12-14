import enum


class ModoEntradaEstoque(enum.StrEnum):
    """Como a nota mexe no estoque ao ser aplicada (mapa de telas 3.6, C4)."""

    AUTOMATICA = "AUTOMATICA"
    POR_ITEM = "POR_ITEM"
    MANUAL = "MANUAL"


class ModoCiencia(enum.StrEnum):
    """Ciência da nota na SEFAZ (C5)."""

    MANUAL = "MANUAL"
    AUTOMATICA = "AUTOMATICA"


class OrigemMarcaRestrita(enum.StrEnum):
    """Quem marcou o produto como restrito ou não (C8). MANUAL vence as regras."""

    AUTOMATICA = "AUTOMATICA"
    MANUAL = "MANUAL"


class TipoMovimento(enum.StrEnum):
    """P4. Sinal da quantidade: entradas +, saídas −; ajuste e estorno, qualquer um."""

    ENTRADA_NOTA = "ENTRADA_NOTA"
    SAIDA_VENDA = "SAIDA_VENDA"
    SAIDA_MANUAL = "SAIDA_MANUAL"
    AJUSTE = "AJUSTE"
    PERDA = "PERDA"
    SALDO_INICIAL = "SALDO_INICIAL"
    ESTORNO = "ESTORNO"


class TipoHistorico(enum.StrEnum):
    """Filtro "tipo" do H1."""

    NOTA_APLICADA = "NOTA_APLICADA"
    NOTA_CONCLUIDA = "NOTA_CONCLUIDA"
    NOTA_REJEITADA = "NOTA_REJEITADA"
    NOTA_IMPORTADA = "NOTA_IMPORTADA"
    CADASTRO_PRODUTO = "CADASTRO_PRODUTO"
    ALTERACAO_PRODUTO = "ALTERACAO_PRODUTO"
    ALTERACAO_PRECO = "ALTERACAO_PRECO"
    MARGEM_INDIVIDUAL = "MARGEM_INDIVIDUAL"
    PRECO_TRAVADO = "PRECO_TRAVADO"
    ESTOQUE = "ESTOQUE"
    VENDA = "VENDA"
    AJUSTE = "AJUSTE"
    PAGAMENTO = "PAGAMENTO"
    LANCAMENTO = "LANCAMENTO"
    MANIFESTACAO = "MANIFESTACAO"
    CONFIGURACAO = "CONFIGURACAO"


class OrigemPreco(enum.StrEnum):
    CADASTRO = "CADASTRO"
    MANUAL = "MANUAL"
    NOTA = "NOTA"


class MargemUsada(enum.StrEnum):
    """Precedência do mapa 3.1 (o travado não sugere preço)."""

    INDIVIDUAL = "INDIVIDUAL"
    NOTA = "NOTA"
    GLOBAL = "GLOBAL"


class EstadoNota(enum.StrEnum):
    """Mapa 2.2. RASCUNHO = "Aguardando aprovação (rascunho)"."""

    AGUARDANDO_CIENCIA = "AGUARDANDO_CIENCIA"
    BAIXANDO_ITENS = "BAIXANDO_ITENS"
    AGUARDANDO_APROVACAO = "AGUARDANDO_APROVACAO"
    RASCUNHO = "RASCUNHO"
    APLICADA = "APLICADA"  # etiquetas pendentes
    CONCLUIDA = "CONCLUIDA"
    REJEITADA = "REJEITADA"
    COM_ERRO = "COM_ERRO"


class OrigemNota(enum.StrEnum):
    SEFAZ = "SEFAZ"
    MANUAL = "MANUAL"


class Manifestacao(enum.StrEnum):
    """Mapa 2.3, atributo paralelo ao estado."""

    SEM = "SEM"
    CIENCIA = "CIENCIA"  # ciência dada, final pendente
    CONFIRMADA = "CONFIRMADA"  # 210200
    DESCONHECIDA = "DESCONHECIDA"  # 210220
    NAO_REALIZADA = "NAO_REALIZADA"  # 210240


class ErroNota(enum.StrEnum):
    """Mensagens da N6."""

    NAO_XML = "NAO_XML"
    NAO_NFE = "NAO_NFE"
    SEM_ITENS = "SEM_ITENS"
    DUPLICADA = "DUPLICADA"


class SituacaoParcela(enum.StrEnum):
    """PREVISTA: veio na nota e a nota ainda não foi aplicada (não é conta a pagar ainda)."""

    PREVISTA = "PREVISTA"
    ABERTA = "ABERTA"
    PAGA = "PAGA"
    CANCELADA = "CANCELADA"  # nota rejeitada


class TipoRegraRestrita(enum.StrEnum):
    """C8, regras A1 a A5."""

    NCM = "NCM"
    CATEGORIA = "CATEGORIA"
    LISTA = "LISTA"  # código de barras ou código de produto (CSV)
    PALAVRA = "PALAVRA"
    FORNECEDOR = "FORNECEDOR"


class FormaPagamento(enum.StrEnum):
    """D15 (venda: PIX a OUTRO) e F2 (pagamento de conta: também BOLETO e TRANSFERENCIA)."""

    PIX = "PIX"
    DINHEIRO = "DINHEIRO"
    DEBITO = "DEBITO"
    CREDITO = "CREDITO"
    BOLETO = "BOLETO"
    TRANSFERENCIA = "TRANSFERENCIA"
    OUTRO = "OUTRO"


FORMAS_VENDA = (FormaPagamento.PIX, FormaPagamento.DINHEIRO, FormaPagamento.DEBITO, FormaPagamento.CREDITO, FormaPagamento.OUTRO)


class DocumentoVenda(enum.StrEnum):
    """C4: tipo de nota da venda. Só marca a venda; o Pet Agro ainda não emite nota na SEFAZ."""

    NFCE = "NFCE"  # modelo 65, consumidor no balcão
    NFE = "NFE"  # modelo 55, com os dados do cliente


class TipoLancamento(enum.StrEnum):
    RECEITA = "RECEITA"
    DESPESA = "DESPESA"


class OrigemLancamento(enum.StrEnum):
    """F4: só MANUAL é do usuário; os outros ficam travados com link para a origem."""

    VENDA = "VENDA"
    PAGAMENTO = "PAGAMENTO"
    ESTORNO = "ESTORNO"  # inverso de outro lançamento (venda estornada, pagamento reaberto, manual estornado)
    MANUAL = "MANUAL"


class TipoEvento(enum.StrEnum):
    """Eventos de manifestação do destinatário (código do tpEvento)."""

    CIENCIA = "210210"
    CONFIRMACAO = "210200"
    DESCONHECIMENTO = "210220"
    NAO_REALIZADA = "210240"


class SituacaoEvento(enum.StrEnum):
    """PENDENTE_ENVIO: gravado no Pet Agro, ainda não aceito pela SEFAZ (assinatura do XML pendente)."""

    PENDENTE_ENVIO = "PENDENTE_ENVIO"
    REGISTRADO = "REGISTRADO"  # cStat 135/136
    REJEITADO = "REJEITADO"
