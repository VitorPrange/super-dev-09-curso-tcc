"""Venda restrita (C8, D14).

Encontro 3: só a marca manual. As regras automáticas (NCM, categoria, lista,
palavras, fornecedor) entram no encontro 5, em `avaliar_regras`.
"""

from dataclasses import dataclass
from enum import StrEnum

from fastapi import HTTPException, status
from sqlalchemy import Select
from sqlalchemy.orm import Session

from app.models import Configuracao, Produto
from app.models.enums import OrigemMarcaRestrita


class MarcaRestrita(StrEnum):
    """Escolha da tela P3: seguir as regras ou forçar um lado (a manual vence)."""

    AUTO = "AUTO"
    RESTRITO = "RESTRITO"
    NAO_RESTRITO = "NAO_RESTRITO"


@dataclass(frozen=True)
class Resultado:
    restrita: bool
    motivo: str | None = None


def avaliar_regras(db: Session, produto: Produto) -> Resultado:
    """Regras automáticas ligadas. Preenchida no encontro 5."""
    return Resultado(False)


def aplicar_marca(db: Session, produto: Produto, marca: MarcaRestrita) -> None:
    if marca is MarcaRestrita.AUTO:
        r = avaliar_regras(db, produto)
        produto.restrita = r.restrita
        produto.restrita_origem = OrigemMarcaRestrita.AUTOMATICA if r.restrita else None
        produto.restrita_motivo = r.motivo
    else:
        produto.restrita = marca is MarcaRestrita.RESTRITO
        produto.restrita_origem = OrigemMarcaRestrita.MANUAL
        produto.restrita_motivo = "Marcado à mão"


def marca_atual(produto: Produto) -> MarcaRestrita:
    if produto.restrita_origem is OrigemMarcaRestrita.MANUAL:
        return MarcaRestrita.RESTRITO if produto.restrita else MarcaRestrita.NAO_RESTRITO
    return MarcaRestrita.AUTO


def mostrar_restritos(db: Session) -> bool:
    config = db.get(Configuracao, 1)
    return bool(config and config.mostrar_restritos)


def filtrar_visiveis(db: Session, consulta: Select, pedir_restritos: bool | None) -> Select:
    """Regra das listas e buscas (D14):
    - sem o filtro: esconde os restritos;
    - filtro `restrita=true`: só os restritos, e só se a opção de C8 estiver ligada;
    - `restrita=false`: só os não restritos."""
    if pedir_restritos:
        if not mostrar_restritos(db):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "O filtro de venda restrita está desligado em Configurações → Vendas restritas",
            )
        return consulta.where(Produto.restrita.is_(True))
    return consulta.where(Produto.restrita.is_(False))


def pode_ver(db: Session, produto: Produto) -> bool:
    """Produto restrito some de tudo quando a opção de C8 está desligada."""
    return not produto.restrita or mostrar_restritos(db)
