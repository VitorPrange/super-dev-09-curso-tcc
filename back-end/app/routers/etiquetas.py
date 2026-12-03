"""Depois de aplicar: etapa 4 "Atualizar etiquetas" (N3) e as abas do detalhe
da nota (N4: itens e decisões, estoque, linha do tempo)."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.database import DbSession
from app.models import MovimentoEstoque, Nota, PrecoHistorico, Produto, RascunhoNota, Usuario
from app.models.enums import EstadoNota, Manifestacao, TipoHistorico
from app.schemas.comum import Qtd
from app.seguranca import UsuarioAtual, usuario_atual
from app.servicos import historico

router = APIRouter(prefix="/api/notas", tags=["etiquetas e detalhe da nota"], dependencies=[Depends(usuario_atual)])


def _nota(db: Session, nota_id: int) -> Nota:
    nota = db.get(Nota, nota_id)
    if nota is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nota não encontrada")
    return nota


def _escolhas(db: Session, nota_id: int) -> RascunhoNota:
    r = db.get(RascunhoNota, nota_id)
    if r is None:
        r = RascunhoNota(nota_id=nota_id, escolhas={})
        db.add(r)
    if r.escolhas is None:
        r.escolhas = {}
    return r


# --- N3 ---


class Etiqueta(BaseModel):
    produto_id: int
    nome: str
    unidade_venda: str
    preco_antes: int | None  # None = produto novo
    preco_novo: int
    quantidade: int
    atualizada: bool


class Etiquetas(BaseModel):
    nota_id: int
    estado: EstadoNota
    total: int
    atualizadas: int
    itens: list[Etiqueta]


class EtiquetaAlteracao(BaseModel):
    atualizada: bool | None = None
    quantidade: int | None = Field(default=None, ge=0, le=999)


def _etiquetas(db: Session, nota: Nota) -> Etiquetas:
    """Entram os produtos com preço alterado pela nota e os produtos novos (N3)."""
    marcas: dict[str, Any] = (_escolhas(db, nota.id).escolhas or {}).get("etiquetas", {})
    linhas = db.execute(
        select(PrecoHistorico, Produto)
        .join(Produto, Produto.id == PrecoHistorico.produto_id)
        .where(PrecoHistorico.nota_id == nota.id)
        .order_by(Produto.nome)
    ).all()
    itens = []
    for h, p in linhas:
        m = marcas.get(str(p.id), {})
        itens.append(
            Etiqueta(
                produto_id=p.id, nome=p.nome, unidade_venda=p.unidade_venda,
                preco_antes=h.preco_anterior, preco_novo=h.preco_novo,
                quantidade=m.get("quantidade", 1), atualizada=bool(m.get("atualizada")),
            )
        )
    return Etiquetas(
        nota_id=nota.id, estado=nota.estado, total=len(itens),
        atualizadas=sum(1 for i in itens if i.atualizada), itens=itens,
    )


def _nota_aplicada(db: Session, nota_id: int) -> Nota:
    nota = _nota(db, nota_id)
    if nota.estado not in (EstadoNota.APLICADA, EstadoNota.CONCLUIDA):
        raise HTTPException(status.HTTP_409_CONFLICT, "As etiquetas só existem depois de aplicar a nota")
    return nota


@router.get("/{nota_id}/etiquetas")
def etiquetas(nota_id: int, db: DbSession) -> Etiquetas:
    return _etiquetas(db, _nota_aplicada(db, nota_id))


@router.patch("/{nota_id}/etiquetas/{produto_id}")
def marcar_etiqueta(nota_id: int, produto_id: int, dados: EtiquetaAlteracao, db: DbSession) -> Etiquetas:
    nota = _nota_aplicada(db, nota_id)
    r = _escolhas(db, nota_id)
    m = r.escolhas.setdefault("etiquetas", {}).setdefault(str(produto_id), {})
    if dados.atualizada is not None:
        m["atualizada"] = dados.atualizada
    if dados.quantidade is not None:
        m["quantidade"] = dados.quantidade
    flag_modified(r, "escolhas")
    db.commit()
    return _etiquetas(db, nota)


@router.post("/{nota_id}/etiquetas/todas")
def marcar_todas(nota_id: int, db: DbSession) -> Etiquetas:
    nota = _nota_aplicada(db, nota_id)
    r = _escolhas(db, nota_id)
    marcas = r.escolhas.setdefault("etiquetas", {})
    for e in _etiquetas(db, nota).itens:
        marcas.setdefault(str(e.produto_id), {})["atualizada"] = True
    flag_modified(r, "escolhas")
    db.commit()
    return _etiquetas(db, nota)


@router.post("/{nota_id}/concluir")
def concluir(nota_id: int, db: DbSession, usuario: UsuarioAtual) -> Etiquetas:
    """N3 "Concluir" (a tela pergunta "Concluir mesmo assim?" se houver pendentes)."""
    nota = _nota_aplicada(db, nota_id)
    if nota.estado is EstadoNota.APLICADA:
        e = _etiquetas(db, nota)
        nota.estado = EstadoNota.CONCLUIDA
        nota.etiquetas_concluidas_em = datetime.now()
        historico.registrar(
            db, TipoHistorico.NOTA_CONCLUIDA, f"Nota {nota.numero or nota.id} concluída", usuario,
            entidade="nota", entidade_id=nota.id,
            depois={"etiquetas": e.total, "atualizadas": e.atualizadas},
        )
        db.commit()
    return _etiquetas(db, nota)


# --- N4 ---


class ItemDecidido(BaseModel):
    item_id: int
    n_item: int
    x_prod: str
    produto_id: int | None
    produto_nome: str | None
    decisao: str | None
    preco_antes: int | None
    preco_depois: int | None
    entrada: float | None


class MovimentoDaNota(BaseModel):
    produto_id: int
    produto_nome: str
    quantidade: Qtd
    saldo_apos: Qtd
    em: datetime


class Evento(BaseModel):
    em: datetime | None  # None = ainda não aconteceu
    titulo: str
    detalhe: str | None = None
    feito: bool


@router.get("/{nota_id}/decisoes")
def decisoes(nota_id: int, db: DbSession) -> list[ItemDecidido]:
    """Aba "Itens e decisões": o que foi gravado ao aplicar (vazio se não foi aplicada)."""
    nota = _nota(db, nota_id)
    r = db.get(RascunhoNota, nota_id)
    aplicado: dict[str, Any] = ((r.escolhas or {}).get("aplicado") or {}).get("itens", {}) if r else {}
    nomes = dict(db.execute(select(Produto.id, Produto.nome).where(Produto.id.in_(
        [a["produto_id"] for a in aplicado.values() if a.get("produto_id")] or [0]
    ))).all())
    saida = []
    for i in nota.itens:
        a = aplicado.get(str(i.id), {})
        pid = a.get("produto_id")
        saida.append(
            ItemDecidido(
                item_id=i.id, n_item=i.n_item, x_prod=i.x_prod, produto_id=pid, produto_nome=nomes.get(pid),
                decisao=a.get("decisao"), preco_antes=a.get("preco_antes"), preco_depois=a.get("preco_depois"),
                entrada=a.get("entrada"),
            )
        )
    return saida


@router.get("/{nota_id}/estoque")
def estoque_da_nota(nota_id: int, db: DbSession) -> list[MovimentoDaNota]:
    _nota(db, nota_id)
    linhas = db.execute(
        select(MovimentoEstoque, Produto.nome)
        .join(Produto, Produto.id == MovimentoEstoque.produto_id)
        .where(MovimentoEstoque.nota_id == nota_id)
        .order_by(MovimentoEstoque.id)
    ).all()
    return [
        MovimentoDaNota(produto_id=m.produto_id, produto_nome=nome, quantidade=m.quantidade, saldo_apos=m.saldo_apos, em=m.em)
        for m, nome in linhas
    ]


def _quem(db: Session, usuario_id: int | None) -> str | None:
    u = db.get(Usuario, usuario_id) if usuario_id else None
    return f"por {u.nome or u.usuario}" if u else None


@router.get("/{nota_id}/linha-do-tempo")
def linha_do_tempo(nota_id: int, db: DbSession) -> list[Evento]:
    """N4: recebida → ciência → aberta → confirmada/rejeitada → etiquetas → manifestação final."""
    n = _nota(db, nota_id)
    eventos = [
        Evento(em=n.recebida_em, titulo="Recebida" if n.origem == "SEFAZ" else "XML importado",
               detalhe=_quem(db, n.importada_por_id), feito=True),
    ]
    if n.origem == "SEFAZ":
        eventos.append(Evento(
            em=n.ciencia_em, titulo="Ciência registrada",
            detalhe="automaticamente" if n.ciencia_automatica else None, feito=n.ciencia_em is not None,
        ))
    eventos.append(Evento(em=n.aberta_em, titulo="Aberta para análise", feito=n.aberta_em is not None))
    if n.estado is EstadoNota.REJEITADA:
        eventos.append(Evento(em=n.decidida_em, titulo="Rejeitada", detalhe=_quem(db, n.decidida_por_id), feito=True))
    else:
        eventos.append(Evento(em=n.decidida_em, titulo="Confirmada e aplicada",
                              detalhe=_quem(db, n.decidida_por_id), feito=n.decidida_em is not None))
        eventos.append(Evento(em=n.etiquetas_concluidas_em, titulo="Etiquetas atualizadas",
                              feito=n.etiquetas_concluidas_em is not None))
    if n.manifestacao is not Manifestacao.SEM:
        final = n.manifestacao not in (Manifestacao.SEM, Manifestacao.CIENCIA)
        eventos.append(Evento(
            em=None, titulo="Manifestação final",
            detalhe=n.manifestacao.value.replace("_", " ").capitalize() if final else "pendente", feito=final,
        ))
    return eventos
