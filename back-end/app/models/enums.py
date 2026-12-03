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
