"""P4 (movimentações), P5 (ajuste por contagem) e P6 (saída manual).
Movimentações nunca são editadas nem apagadas."""

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import func, select

from app.database import DbSession
from app.models import Configuracao, MovimentoEstoque, Nota, Produto, Usuario
from app.models.enums import TipoHistorico, TipoMovimento
from app.schemas.comum import Pagina, Qtd
from app.seguranca import UsuarioAtual, usuario_atual
from app.servicos import estoque, historico, planilha, restrita

router = APIRouter(prefix="/api/estoque", tags=["estoque"], dependencies=[Depends(usuario_atual)])

Texto = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
MotivoAjuste = Literal["Contagem", "Perda", "Avaria", "Vencimento", "Outro"]
MotivoSaida = Literal["Perda", "Uso interno", "Devolução ao fornecedor", "Avaria", "Vencimento", "Outro"]


class MovimentoSaida(BaseModel):
    id: int
    em: datetime
    produto_id: int
    produto_nome: str
    unidade_venda: str
    tipo: TipoMovimento
    quantidade: Qtd
    saldo_apos: Qtd
    motivo: str | None
    observacao: str | None
    nota_id: int | None
    nota_numero: str | None
    venda_id: int | None
    usuario_nome: str | None


@router.get("/movimentacoes")
def movimentacoes(
    db: DbSession,
    produto_id: int | None = None,
    tipo: Annotated[list[TipoMovimento] | None, Query()] = None,
    de: date | None = None,
    ate: date | None = None,
    q: str | None = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=100)] = 30,
) -> Pagina[MovimentoSaida]:
    filtros = []
    if not restrita.mostrar_restritos(db):
        filtros.append(Produto.restrita.is_(False))
    if produto_id is not None:
        filtros.append(MovimentoEstoque.produto_id == produto_id)
    if tipo:
        filtros.append(MovimentoEstoque.tipo.in_(tipo))
    if de:
        filtros.append(MovimentoEstoque.em >= datetime.combine(de, time.min))
    if ate:
        filtros.append(MovimentoEstoque.em < datetime.combine(ate + timedelta(days=1), time.min))
    if q and q.strip():
        filtros.append(Produto.nome.contains(q.strip(), autoescape=True))

    base = select(MovimentoEstoque).join(Produto, Produto.id == MovimentoEstoque.produto_id).where(*filtros)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    linhas = db.execute(
        select(MovimentoEstoque, Produto.nome, Produto.unidade_venda, Nota.numero,
               func.coalesce(func.nullif(Usuario.nome, ""), Usuario.usuario))
        .join(Produto, Produto.id == MovimentoEstoque.produto_id)
        .outerjoin(Nota, Nota.id == MovimentoEstoque.nota_id)
        .outerjoin(Usuario, Usuario.id == MovimentoEstoque.usuario_id)
        .where(*filtros)
        .order_by(MovimentoEstoque.em.desc(), MovimentoEstoque.id.desc())
        .offset((pagina - 1) * por_pagina).limit(por_pagina)
    ).all()
    return Pagina(
        itens=[
            MovimentoSaida(
                id=m.id, em=m.em, produto_id=m.produto_id, produto_nome=nome, unidade_venda=un, tipo=m.tipo,
                quantidade=m.quantidade, saldo_apos=m.saldo_apos, motivo=m.motivo, observacao=m.observacao,
                nota_id=m.nota_id, nota_numero=numero, venda_id=m.venda_id, usuario_nome=quem,
            )
            for m, nome, un, numero, quem in linhas
        ],
        total=total, pagina=pagina, por_pagina=por_pagina,
    )


NOME_TIPO = {
    "ENTRADA_NOTA": "Entrada por nota", "SAIDA_VENDA": "Venda", "SAIDA_MANUAL": "Saída manual", "AJUSTE": "Ajuste",
    "PERDA": "Perda", "SALDO_INICIAL": "Saldo inicial", "ESTORNO": "Estorno",
}


@router.get("/movimentacoes/exportar")
def exportar_movimentacoes(
    db: DbSession,
    produto_id: int | None = None,
    tipo: Annotated[list[TipoMovimento] | None, Query()] = None,
    de: date | None = None,
    ate: date | None = None,
    q: str | None = None,
):
    """Botão "Exportar": a lista inteira, com os mesmos filtros da tela, como planilha."""
    itens = planilha.todas_as_paginas(
        lambda pagina, por_pagina: movimentacoes(db, produto_id, tipo, de, ate, q, pagina, por_pagina)
    )
    return planilha.resposta(
        f"movimentacoes-{date.today():%Y-%m-%d}.csv",
        ["Data", "Produto", "Unidade", "Tipo", "Quantidade", "Saldo depois", "Origem", "Motivo", "Observação", "Feito por"],
        (
            [m.em, m.produto_nome, m.unidade_venda, NOME_TIPO.get(m.tipo, m.tipo), m.quantidade, m.saldo_apos,
             f"NF-e {m.nota_numero}" if m.nota_id else f"Venda nº {m.venda_id}" if m.venda_id else "",
             m.motivo, m.observacao, m.usuario_nome]
            for m in itens
        ),
    )


# --- P5 ---


class LinhaAjuste(BaseModel):
    produto_id: int
    contado: Annotated[Qtd, Field(ge=0)]
    motivo: MotivoAjuste = "Contagem"


class Ajuste(BaseModel):
    itens: Annotated[list[LinhaAjuste], Field(min_length=1, max_length=500)]
    observacao: Texto | None = None
    autorizado: bool


class ResultadoEstoque(BaseModel):
    movimentos: int
    itens: list[MovimentoSaida]


def _produto(db, produto_id: int) -> Produto:
    p = db.get(Produto, produto_id)
    if p is None or not restrita.pode_ver(db, p):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Produto {produto_id} não encontrado")
    return p


def _resultado(db, ids: list[int]) -> ResultadoEstoque:
    if not ids:
        return ResultadoEstoque(movimentos=0, itens=[])
    pagina = movimentacoes(db, por_pagina=100)
    return ResultadoEstoque(movimentos=len(ids), itens=[m for m in pagina.itens if m.id in ids])


@router.post("/ajuste")
def ajustar(dados: Ajuste, db: DbSession, usuario: UsuarioAtual) -> ResultadoEstoque:
    """Contagem física: a diferença (contado − saldo) vira um movimento "Ajuste". Sem diferença, nada é gravado."""
    if not dados.autorizado:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Marque a autorização para ajustar")
    config = db.get(Configuracao, 1)
    assert config is not None
    ids: list[int] = []
    for linha in dados.itens:
        p = _produto(db, linha.produto_id)
        estoque.conferir_inteiro(config, p, linha.contado)
        diferenca = linha.contado - p.estoque_atual
        if diferenca == 0:
            continue
        m = estoque.movimentar(
            db, p, TipoMovimento.AJUSTE, diferenca, usuario, motivo=linha.motivo, observacao=dados.observacao or None,
        )
        db.flush()
        ids.append(m.id)
        historico.registrar(
            db, TipoHistorico.AJUSTE, f"Estoque de {p.nome} ajustado ({linha.motivo})", usuario,
            entidade="produto", entidade_id=p.id,
            antes={"estoque": p.estoque_atual - diferenca}, depois={"estoque": p.estoque_atual},
        )
    db.commit()
    return _resultado(db, ids)


# --- P6 ---


class LinhaSaida(BaseModel):
    produto_id: int
    quantidade: Annotated[Qtd, Field(gt=0)]
    motivo: MotivoSaida = "Outro"
    observacao: Texto | None = None


class SaidaManual(BaseModel):
    itens: Annotated[list[LinhaSaida], Field(min_length=1, max_length=200)]


@router.post("/saida")
def saida_manual(dados: SaidaManual, db: DbSession, usuario: UsuarioAtual) -> ResultadoEstoque:
    """Saída que não é venda. Saldo insuficiente bloqueia tudo (409), salvo "Permitir saldo negativo" (C4)."""
    config = db.get(Configuracao, 1)
    assert config is not None
    ids: list[int] = []
    try:
        for linha in dados.itens:
            p = _produto(db, linha.produto_id)
            estoque.conferir_inteiro(config, p, linha.quantidade)
            tipo = TipoMovimento.PERDA if linha.motivo == "Perda" else TipoMovimento.SAIDA_MANUAL
            m = estoque.movimentar(
                db, p, tipo, -Decimal(linha.quantidade), usuario,
                permitir_negativo=config.permitir_saldo_negativo, motivo=linha.motivo, observacao=linha.observacao or None,
            )
            db.flush()
            ids.append(m.id)
            historico.registrar(
                db, TipoHistorico.ESTOQUE, f"Saída manual de {p.nome} ({linha.motivo})", usuario,
                entidade="produto", entidade_id=p.id, depois={"quantidade": -linha.quantidade, "estoque": p.estoque_atual},
            )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return _resultado(db, ids)
