"""P7 — Venda rápida com leitor de código de barras, e estorno."""

from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session, selectinload

from app.database import DbSession
from app.models import Configuracao, ItemVenda, Lancamento, Produto, Venda
from app.models.enums import (
    FORMAS_VENDA,
    DocumentoVenda,
    FormaPagamento,
    OrigemLancamento,
    TipoHistorico,
    TipoLancamento,
    TipoMovimento,
)
from app.routers.produtos import linha
from app.schemas.comum import Pagina, Qtd
from app.schemas.produto import ProdutoLido
from app.seguranca import UsuarioAtual, usuario_atual
from app.servicos import balanca, estoque, financeiro, historico, restrita

router = APIRouter(prefix="/api", tags=["venda rápida"], dependencies=[Depends(usuario_atual)])

Observacao = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]


def _para_venda(db: Session, filtro: ColumnElement[bool]) -> Produto | None:
    p = db.scalar(select(Produto).where(filtro, Produto.ativo.is_(True)).options(selectinload(Produto.categoria)))
    return p if p is not None and restrita.pode_ver(db, p) else None


@router.get("/produtos/codigo/{codigo}")
def por_codigo(codigo: str, db: DbSession) -> ProdutoLido:
    """Leitor (P7): código de barras do produto ou etiqueta de peso da balança.
    Produto inativo também é "não cadastrado" para a venda.
    PLACEHOLDER (D14, detalhe): com a opção de C8 desligada, o restrito some aqui também."""
    codigo = codigo.strip()
    # O código de barras cadastrado vence: só o que ninguém usa é lido como etiqueta.
    if p := _para_venda(db, Produto.codigo_barras == codigo):
        return ProdutoLido(**linha(p).model_dump())
    etiqueta = balanca.ler(codigo)
    if etiqueta is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Código {codigo} não cadastrado")
    p = _para_venda(db, Produto.codigo_balanca == etiqueta.codigo)
    if p is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            {"mensagem": f"Nenhum produto à venda com o código {etiqueta.codigo} na balança", "codigo_balanca": etiqueta.codigo},
        )
    qtd = balanca.quantidade(etiqueta.total, p.preco_venda, p.unidade_venda)
    if qtd is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"{p.nome}: a etiqueta marca {reais(etiqueta.total)}, e não bate com o preço no Pet Agro "
            f"({reais(p.preco_venda)} / {p.unidade_venda}). Confira o preço na balança ou venda pelo nome",
        )
    return ProdutoLido(**linha(p).model_dump(), quantidade=qtd)


class ItemVendaEntrada(BaseModel):
    produto_id: int
    quantidade: Annotated[Qtd, Field(gt=0)]


Parcelas = Annotated[int, Field(ge=1, le=24)]


class VendaEntrada(BaseModel):
    itens: Annotated[list[ItemVendaEntrada], Field(min_length=1, max_length=200)]
    forma_pagamento: FormaPagamento | None = None
    parcelas: Parcelas | None = None
    observacao: Observacao | None = None


class VendaSoValor(BaseModel):
    """Venda sem itens, só o valor: ex. o fiado que o cliente veio pagar no fim do mês."""

    valor: Annotated[int, Field(gt=0, le=2_000_000_000)]
    forma_pagamento: FormaPagamento | None = None
    parcelas: Parcelas | None = None
    observacao: Observacao | None = None


class ItemVendaSaida(BaseModel):
    produto_id: int
    produto_nome: str
    unidade_venda: str
    quantidade: Qtd
    preco_unitario: int
    subtotal: int


class VendaSaida(BaseModel):
    id: int
    total: int
    forma_pagamento: FormaPagamento | None
    parcelas: int | None
    documento: DocumentoVenda | None
    observacao: str | None
    em: datetime
    qtd_itens: int
    itens: list[ItemVendaSaida]
    estornada_em: datetime | None
    estorno_motivo: str | None


class Estorno(BaseModel):
    motivo: Observacao | None = None


def saida(v: Venda) -> VendaSaida:
    return VendaSaida(
        id=v.id, total=v.total, forma_pagamento=v.forma_pagamento, parcelas=v.parcelas,
        documento=v.documento, observacao=v.observacao, em=v.em,
        qtd_itens=len(v.itens),
        itens=[
            ItemVendaSaida(
                produto_id=i.produto_id, produto_nome=i.produto.nome, unidade_venda=i.produto.unidade_venda,
                quantidade=i.quantidade, preco_unitario=i.preco_unitario, subtotal=i.subtotal,
            )
            for i in v.itens
        ],
        estornada_em=v.estornada_em, estorno_motivo=v.estorno_motivo,
    )


def _carregar(db: Session, venda_id: int) -> Venda:
    v = db.scalar(
        select(Venda).where(Venda.id == venda_id).options(selectinload(Venda.itens).selectinload(ItemVenda.produto))
    )
    if v is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Venda não encontrada")
    return v


def reais(centavos: int) -> str:
    return "R$ " + f"{centavos / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


NOME_FORMA = {"PIX": "Pix", "DINHEIRO": "Dinheiro", "DEBITO": "Débito", "CREDITO": "Crédito", "OUTRO": "Outro"}


def resumo(v: Venda) -> str:
    """Texto do histórico: número, observação (nome do cliente, para a busca achar), itens, total e forma."""
    partes = [f"Venda nº {v.id}" + ("" if v.itens else " só com valor")]
    if v.observacao:
        partes.append(v.observacao)
    if v.itens:
        partes.append(f"{len(v.itens)} {'item' if len(v.itens) == 1 else 'itens'}")
    forma = NOME_FORMA.get(v.forma_pagamento or "", "")
    if forma and v.parcelas and v.parcelas > 1:
        forma += f" em {v.parcelas}x"
    partes.append(reais(v.total) + (f" ({forma})" if forma else ""))
    return " — ".join(partes)


def _forma(config: Configuracao, forma: FormaPagamento | None, parcelas: int | None) -> tuple[FormaPagamento | None, int | None]:
    if config.pedir_forma_pagamento and forma is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Escolha a forma de pagamento")
    if forma is not None and forma not in FORMAS_VENDA:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Forma de pagamento inválida para venda")
    if not config.pedir_forma_pagamento:
        return None, None
    return forma, (parcelas if forma is FormaPagamento.CREDITO else None)


def _fechar(db: Session, venda: Venda, usuario: UsuarioAtual) -> None:
    """Receita no financeiro + histórico, na mesma transação da venda."""
    financeiro.lancar(
        db, TipoLancamento.RECEITA, venda.total, f"Venda nº {venda.id}", "Vendas", OrigemLancamento.VENDA,
        usuario, forma=venda.forma_pagamento, venda_id=venda.id, observacao=venda.observacao,
    )
    historico.registrar(
        db, TipoHistorico.VENDA, resumo(venda), usuario, entidade="venda", entidade_id=venda.id,
        depois={
            "total": venda.total, "forma_pagamento": venda.forma_pagamento, "parcelas": venda.parcelas,
            "documento": venda.documento,
            "observacao": venda.observacao,
            "itens": [f"{i.produto.nome} × {i.quantidade.normalize():f} {i.produto.unidade_venda}" for i in venda.itens],
        },
    )


def subtotal(quantidade: Decimal, preco: int) -> int:
    return int((quantidade * preco).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


@router.post("/vendas", status_code=status.HTTP_201_CREATED)
def vender(dados: VendaEntrada, db: DbSession, usuario: UsuarioAtual) -> VendaSaida:
    """Uma transação: baixa o estoque, lança a receita (total inteiro na forma escolhida, D15) e grava o histórico."""
    config = db.get(Configuracao, 1)
    assert config is not None
    forma, parcelas = _forma(config, dados.forma_pagamento, dados.parcelas)

    # Mesmo produto lido em linhas separadas vira uma linha só.
    quantidades: dict[int, Decimal] = {}
    for i in dados.itens:
        quantidades[i.produto_id] = quantidades.get(i.produto_id, Decimal(0)) + i.quantidade

    venda = Venda(
        total=0, forma_pagamento=forma, parcelas=parcelas, documento=config.documento_venda,
        observacao=dados.observacao or None, usuario_id=usuario.id,
    )
    db.add(venda)
    db.flush()
    try:
        for produto_id, qtd in quantidades.items():
            p = db.get(Produto, produto_id)
            if p is None or not p.ativo:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Produto {produto_id} não encontrado")
            estoque.conferir_inteiro(config, p, qtd)
            item = ItemVenda(produto_id=p.id, quantidade=qtd, preco_unitario=p.preco_venda, subtotal=subtotal(qtd, p.preco_venda))
            venda.itens.append(item)
            venda.total += item.subtotal
            estoque.movimentar(
                db, p, TipoMovimento.SAIDA_VENDA, -qtd, usuario,
                permitir_negativo=config.permitir_saldo_negativo, venda_id=venda.id,
            )
        db.flush()
        for i in venda.itens:
            db.refresh(i, ["produto"])
        _fechar(db, venda, usuario)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return saida(_carregar(db, venda.id))


@router.post("/vendas/so-valor", status_code=status.HTTP_201_CREATED)
def vender_so_valor(dados: VendaSoValor, db: DbSession, usuario: UsuarioAtual) -> VendaSaida:
    """Só o valor, sem itens e sem mexer no estoque (fiado pago no fim do mês, por exemplo)."""
    config = db.get(Configuracao, 1)
    assert config is not None
    forma, parcelas = _forma(config, dados.forma_pagamento, dados.parcelas)
    venda = Venda(total=dados.valor, forma_pagamento=forma, parcelas=parcelas, documento=config.documento_venda,
                  observacao=dados.observacao or None, usuario_id=usuario.id)
    db.add(venda)
    db.flush()
    _fechar(db, venda, usuario)
    db.commit()
    return saida(_carregar(db, venda.id))


@router.get("/vendas")
def listar(
    db: DbSession,
    de: date | None = None,
    ate: date | None = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Pagina[VendaSaida]:
    """Sem filtro de data: as de hoje ("Últimas saídas de hoje")."""
    de = de or date.today()
    filtros = [Venda.em >= datetime.combine(de, time.min)]
    if ate:
        filtros.append(Venda.em < datetime.combine(ate + timedelta(days=1), time.min))
    total = db.scalar(select(func.count()).select_from(Venda).where(*filtros)) or 0
    vendas = db.scalars(
        select(Venda).where(*filtros).order_by(Venda.em.desc(), Venda.id.desc())
        .offset((pagina - 1) * por_pagina).limit(por_pagina)
        .options(selectinload(Venda.itens).selectinload(ItemVenda.produto))
    ).all()
    return Pagina(itens=[saida(v) for v in vendas], total=total, pagina=pagina, por_pagina=por_pagina)


@router.get("/vendas/{venda_id}")
def detalhe(venda_id: int, db: DbSession) -> VendaSaida:
    return saida(_carregar(db, venda_id))


@router.post("/vendas/{venda_id}/estornar")
def estornar(venda_id: int, dados: Estorno, db: DbSession, usuario: UsuarioAtual) -> VendaSaida:
    """Movimentos "Estorno" (devolvem ao estoque) e lançamento inverso. Nada é apagado."""
    v = _carregar(db, venda_id)
    if v.estornada_em is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta venda já foi estornada")
    for i in v.itens:
        estoque.movimentar(
            db, i.produto, TipoMovimento.ESTORNO, i.quantidade, usuario, venda_id=v.id,
            observacao=f"Estorno da venda nº {v.id}",
        )
    receita = db.scalar(
        select(Lancamento).where(Lancamento.venda_id == v.id, Lancamento.origem == OrigemLancamento.VENDA)
    )
    if receita is not None:
        financeiro.estornar(db, receita, dados.motivo or "Venda estornada", usuario)
    v.estornada_em = datetime.now()
    v.estornada_por_id = usuario.id
    v.estorno_motivo = dados.motivo or None
    historico.registrar(
        db, TipoHistorico.VENDA, f"Estorno da {resumo(v)[0].lower()}{resumo(v)[1:]}", usuario,
        entidade="venda", entidade_id=v.id,
        antes={"total": v.total}, depois={"estornada": True, "motivo": dados.motivo, "observacao": v.observacao},
    )
    db.commit()
    return saida(_carregar(db, v.id))
