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
