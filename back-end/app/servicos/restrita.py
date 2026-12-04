"""Venda restrita (C8, D14).

O produto é marcado se QUALQUER regra ligada bater. A marca manual vence as
regras nos dois sentidos. O item marcado é tratado como qualquer outro; só fica
escondido das listas e buscas.
"""

import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import StrEnum

from fastapi import HTTPException, status
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.models import Categoria, Configuracao, Fornecedor, Produto, RegraRestrita, Vinculo
from app.models.enums import OrigemMarcaRestrita, TipoRegraRestrita


class MarcaRestrita(StrEnum):
    """Escolha da tela P3/N2: seguir as regras ou forçar um lado (a manual vence)."""

    AUTO = "AUTO"
    RESTRITO = "RESTRITO"
    NAO_RESTRITO = "NAO_RESTRITO"


@dataclass(frozen=True)
class Resultado:
    restrita: bool
    motivo: str | None = None


@dataclass
class RegrasAtivas:
    ncms: list[str] = field(default_factory=list)
    categorias: dict[int, str] = field(default_factory=dict)  # id → nome
    lista: set[str] = field(default_factory=set)
    palavras: list[str] = field(default_factory=list)
    fornecedores: dict[int, str] = field(default_factory=dict)


@dataclass
class Dados:
    """O que se sabe do item ou produto na hora de avaliar."""

    ncm: str | None = None
    categoria_id: int | None = None
    codigos: set[str] = field(default_factory=set)  # código de barras, cEAN, cProd
    descricao: str = ""
    fornecedor_ids: set[int] = field(default_factory=set)


def normalizar(texto: str) -> str:
    """Minúsculas e sem acento, para comparar palavras."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sem_acento.lower()


def avaliar(d: Dados, r: RegrasAtivas) -> Resultado:
    """Função pura. Ordem dos motivos: do mais preciso (NCM) ao menos (fornecedor)."""
    if d.ncm:
        for ncm in r.ncms:
            if d.ncm == ncm:  # só o código completo, de 8 números (decisão do TCC 2, dúvida 20)
                return Resultado(True, f"NCM da lista ({ncm})")
    if d.categoria_id is not None and d.categoria_id in r.categorias:
        return Resultado(True, f"Categoria restrita ({r.categorias[d.categoria_id]})")
    codigo = next((c for c in d.codigos if c in r.lista), None)
    if codigo:
        return Resultado(True, f"Lista importada ({codigo})")
    if d.descricao and r.palavras:
        texto = normalizar(d.descricao)
        for palavra in r.palavras:
            if normalizar(palavra) in texto:
                return Resultado(True, f"Palavra '{palavra}' na descrição")
    forn = next((f for f in d.fornecedor_ids if f in r.fornecedores), None)
    if forn is not None:
        return Resultado(True, f"Fornecedor marcado ({r.fornecedores[forn]})")
    return Resultado(False)


def carregar_regras(db: Session) -> RegrasAtivas:
    config = db.get(Configuracao, 1)
    regras = RegrasAtivas()
    if config is None:
        return regras
    valores: dict[TipoRegraRestrita, list[str]] = {t: [] for t in TipoRegraRestrita}
    for tipo, valor in db.execute(select(RegraRestrita.tipo, RegraRestrita.valor)):
        valores[tipo].append(valor)
    if config.regra_ncm_ativa:
        regras.ncms = valores[TipoRegraRestrita.NCM]
    if config.regra_categoria_ativa and valores[TipoRegraRestrita.CATEGORIA]:
        ids = [int(v) for v in valores[TipoRegraRestrita.CATEGORIA]]
        regras.categorias = dict(db.execute(select(Categoria.id, Categoria.nome).where(Categoria.id.in_(ids))).all())
    if config.regra_lista_ativa:
        regras.lista = set(valores[TipoRegraRestrita.LISTA])
    if config.regra_palavra_ativa:
        regras.palavras = valores[TipoRegraRestrita.PALAVRA]
    if config.regra_fornecedor_ativa and valores[TipoRegraRestrita.FORNECEDOR]:
        ids = [int(v) for v in valores[TipoRegraRestrita.FORNECEDOR]]
        regras.fornecedores = {
            i: apelido or nome
            for i, nome, apelido in db.execute(
                select(Fornecedor.id, Fornecedor.nome, Fornecedor.apelido).where(Fornecedor.id.in_(ids))
            )
        }
    return regras


def dados_do_produto(db: Session, p: Produto) -> Dados:
    vinculos = db.execute(
        select(Vinculo.fornecedor_id, Vinculo.codigo_fornecedor).where(Vinculo.produto_id == p.id)
    ).all() if p.id else []
    codigos = {c for _, c in vinculos}
    if p.codigo_barras:
        codigos.add(p.codigo_barras)
    return Dados(
        ncm=p.ncm, categoria_id=p.categoria_id, codigos=codigos,
        descricao=p.nome, fornecedor_ids={f for f, _ in vinculos},
    )


def avaliar_regras(db: Session, produto: Produto, regras: RegrasAtivas | None = None) -> Resultado:
    return avaliar(dados_do_produto(db, produto), regras or carregar_regras(db))


def aplicar_marca(
    db: Session, produto: Produto, marca: MarcaRestrita, regras: RegrasAtivas | None = None
) -> None:
    if marca is MarcaRestrita.AUTO:
        r = avaliar_regras(db, produto, regras)
        produto.restrita = r.restrita
        produto.restrita_origem = OrigemMarcaRestrita.AUTOMATICA if r.restrita else None
        produto.restrita_motivo = r.motivo
    else:
        produto.restrita = marca is MarcaRestrita.RESTRITO
        produto.restrita_origem = OrigemMarcaRestrita.MANUAL
        produto.restrita_motivo = "Marcado manualmente"


def marca_atual(produto: Produto) -> MarcaRestrita:
    if produto.restrita_origem is OrigemMarcaRestrita.MANUAL:
        return MarcaRestrita.RESTRITO if produto.restrita else MarcaRestrita.NAO_RESTRITO
    return MarcaRestrita.AUTO


def produtos_automaticos(db: Session) -> Iterable[Produto]:
    """Produtos que seguem as regras (sem marca manual)."""
    return db.scalars(
        select(Produto).where(
            (Produto.restrita_origem.is_(None)) | (Produto.restrita_origem == OrigemMarcaRestrita.AUTOMATICA)
        )
    )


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
