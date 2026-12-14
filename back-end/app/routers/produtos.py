from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database import DbSession
from app.models import (
    Categoria,
    Fornecedor,
    MargemIndividual,
    MovimentoEstoque,
    PrecoHistorico,
    PrecoTravado,
    Produto,
    Usuario,
    Vinculo,
)
from app.models.enums import OrigemPreco, TipoHistorico, TipoMovimento
from app.schemas.comum import Pagina
from app.schemas.produto import (
    CategoriaResumo,
    MovimentoSaida,
    PrecoHistoricoSaida,
    ProdutoAlteracao,
    ProdutoDetalhe,
    ProdutoEntrada,
    ProdutoLinha,
    SituacaoEstoque,
    VinculoSaida,
    situacao_estoque,
)
from app.seguranca import UsuarioAtual, usuario_atual
from app.servicos import abreviacao, estoque, historico, planilha, restrita

router = APIRouter(
    prefix="/api/produtos", tags=["produtos"], dependencies=[Depends(usuario_atual)]
)


class Ordem(StrEnum):
    NOME = "nome"
    NOME_DESC = "-nome"
    PRECO = "preco"
    PRECO_DESC = "-preco"
    ESTOQUE = "estoque"
    ESTOQUE_DESC = "-estoque"
    ATUALIZADO = "atualizado"
    ATUALIZADO_DESC = "-atualizado"


_COLUNA_ORDEM = {
    "nome": Produto.nome,
    "preco": Produto.preco_venda,
    "estoque": Produto.estoque_atual,
    "atualizado": Produto.atualizado_em,
}


def _com_relacoes(consulta: Select) -> Select:
    return consulta.options(
        joinedload(Produto.categoria),
        selectinload(Produto.preco_travado),
        selectinload(Produto.margem_individual),
    )


def linha(p: Produto) -> ProdutoLinha:
    return ProdutoLinha(
        id=p.id,
        nome=p.nome,
        categoria=CategoriaResumo.model_validate(p.categoria),
        unidade_venda=p.unidade_venda,
        estoque_atual=p.estoque_atual,
        estoque_minimo=p.estoque_minimo,
        preco_venda=p.preco_venda,
        ultimo_custo=p.ultimo_custo,
        codigo_barras=p.codigo_barras,
        atualizado_em=p.atualizado_em,
        situacao_estoque=situacao_estoque(p.estoque_atual, p.estoque_minimo),
        preco_travado=p.preco_travado is not None,
        margem_individual=p.margem_individual.percentual if p.margem_individual else None,
        restrita=p.restrita,
        ativo=p.ativo,
    )


def buscar_visivel(db: Session, produto_id: int) -> Produto:
    """404 também para produto restrito com a opção de C8 desligada (D14)."""
    produto = db.scalar(_com_relacoes(select(Produto)).where(Produto.id == produto_id))
    if produto is None or not restrita.pode_ver(db, produto):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Produto não encontrado")
    return produto


@router.get("")
def listar(
    db: DbSession,
    q: Annotated[str | None, Query(max_length=120)] = None,
    categoria_id: int | None = None,
    estoque: SituacaoEstoque | None = None,
    restrita_: Annotated[bool | None, Query(alias="restrita")] = None,
    travado: bool | None = None,
    margem_individual: bool | None = None,
    incluir_inativos: bool = False,
    ordenar: Ordem = Ordem.NOME,
    pagina: Annotated[int, Query(ge=1)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=200)] = 25,
) -> Pagina[ProdutoLinha]:
    """P1. Restritos ficam fora, a menos que se peça `restrita=true` (D14)."""
    consulta = select(Produto)
    consulta = restrita.filtrar_visiveis(db, consulta, restrita_)
    if q and (termo := q.strip()):
        no_fornecedor = select(Vinculo.id).where(
            Vinculo.produto_id == Produto.id, Vinculo.codigo_fornecedor == termo
        )
        consulta = consulta.where(
            or_(
                Produto.nome.contains(termo, autoescape=True),
                Produto.codigo_barras == termo,
                no_fornecedor.exists(),
            )
        )
    if categoria_id is not None:
        consulta = consulta.where(Produto.categoria_id == categoria_id)
    if estoque is SituacaoEstoque.SEM:
        consulta = consulta.where(Produto.estoque_atual <= 0)
    elif estoque is SituacaoEstoque.BAIXO:
        consulta = consulta.where(
            Produto.estoque_atual > 0, Produto.estoque_atual <= Produto.estoque_minimo
        )
    elif estoque is SituacaoEstoque.NORMAL:
        consulta = consulta.where(Produto.estoque_atual > Produto.estoque_minimo)
    if travado is not None:
        tem = Produto.preco_travado.has()
        consulta = consulta.where(tem if travado else ~tem)
    if margem_individual is not None:
        tem = Produto.margem_individual.has()
        consulta = consulta.where(tem if margem_individual else ~tem)
    if not incluir_inativos:
        consulta = consulta.where(Produto.ativo.is_(True))

    total = db.scalar(select(func.count()).select_from(consulta.subquery())) or 0

    campo = _COLUNA_ORDEM[ordenar.value.lstrip("-")]
    consulta = consulta.order_by(
        campo.desc() if ordenar.value.startswith("-") else campo, Produto.id
    )
    produtos = db.scalars(
        _com_relacoes(consulta).offset((pagina - 1) * por_pagina).limit(por_pagina)
    ).unique()
    return Pagina(
        itens=[linha(p) for p in produtos], total=total, pagina=pagina, por_pagina=por_pagina
    )


@router.get("/exportar")
def exportar(
    db: DbSession,
    q: Annotated[str | None, Query(max_length=120)] = None,
    categoria_id: int | None = None,
    estoque: SituacaoEstoque | None = None,
    restrita_: Annotated[bool | None, Query(alias="restrita")] = None,
    travado: bool | None = None,
    margem_individual: bool | None = None,
    incluir_inativos: bool = False,
    ordenar: Ordem = Ordem.NOME,
):
    """"Exportar lista" do catálogo: os produtos com os mesmos filtros da tela, como planilha."""
    itens = planilha.todas_as_paginas(lambda pagina, por_pagina: listar(
        db, q, categoria_id, estoque, restrita_, travado, margem_individual, incluir_inativos, ordenar, pagina, por_pagina,
    ))
    situacao = {"NORMAL": "Normal", "BAIXO": "Estoque baixo", "SEM": "Sem estoque"}
    return planilha.resposta(
        f"produtos-{date.today():%Y-%m-%d}.csv",
        ["Produto", "Categoria", "Código de barras", "Unidade", "Estoque", "Mínimo", "Situação", "Preço de venda (R$)",
         "Último custo (R$)", "Preço travado", "Margem individual (%)", "Venda restrita", "Ativo"],
        (
            [p.nome, p.categoria.nome, p.codigo_barras, p.unidade_venda, p.estoque_atual, p.estoque_minimo,
             situacao.get(p.situacao_estoque, p.situacao_estoque), planilha.reais(p.preco_venda),
             p.ultimo_custo, p.preco_travado, p.margem_individual, p.restrita, p.ativo]
            for p in itens
        ),
    )


@router.get("/{produto_id}")
def detalhe(produto_id: int, db: DbSession) -> ProdutoDetalhe:
    """P2, com as quatro abas."""
    p = buscar_visivel(db, produto_id)
    movimentos = db.scalars(
        select(MovimentoEstoque)
        .where(MovimentoEstoque.produto_id == p.id)
        .order_by(MovimentoEstoque.em.desc(), MovimentoEstoque.id.desc())
        .limit(10)
    )
    # Quanto saiu nos últimos 30 dias (venda, saída manual e perda), menos o que voltou por estorno de venda.
    saidas_30_dias = db.scalar(
        select(func.coalesce(func.sum(MovimentoEstoque.quantidade), 0)).where(
            MovimentoEstoque.produto_id == p.id,
            MovimentoEstoque.em >= datetime.now() - timedelta(days=30),
            or_(
                MovimentoEstoque.tipo.in_([TipoMovimento.SAIDA_VENDA, TipoMovimento.SAIDA_MANUAL, TipoMovimento.PERDA]),
                (MovimentoEstoque.tipo == TipoMovimento.ESTORNO) & MovimentoEstoque.venda_id.is_not(None),
            ),
        )
    ) or 0
    precos = db.scalars(
        select(PrecoHistorico)
        .where(PrecoHistorico.produto_id == p.id)
        .order_by(PrecoHistorico.em.desc(), PrecoHistorico.id.desc())
    )
    vinculos = db.execute(
        select(Vinculo, Fornecedor.nome, Fornecedor.apelido)
        .join(Fornecedor)
        .where(Vinculo.produto_id == p.id)
        .order_by(Fornecedor.nome)
    )
    return ProdutoDetalhe(
        **linha(p).model_dump(),
        codigo_balanca=p.codigo_balanca,
        ncm=p.ncm,
        observacoes=p.observacoes,
        restrita_marca=restrita.marca_atual(p),
        restrita_motivo=p.restrita_motivo,
        criado_em=p.criado_em,
        movimentos=[MovimentoSaida.model_validate(m) for m in movimentos],
        saidas_30_dias=max(-saidas_30_dias, 0),
        historico_precos=[PrecoHistoricoSaida.model_validate(h) for h in precos],
        fornecedores=[
            VinculoSaida(
                id=v.id,
                fornecedor_id=v.fornecedor_id,
                fornecedor_nome=apelido or nome,
                codigo_fornecedor=v.codigo_fornecedor,
                fator_conversao=v.fator_conversao,
                ultimo_custo=v.ultimo_custo,
            )
            for v, nome, apelido in vinculos
        ],
    )


def _validar(db: Session, dados: ProdutoAlteracao | ProdutoEntrada, produto_id: int | None) -> None:
    if db.get(Categoria, dados.categoria_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Categoria não encontrada")
    if dados.codigo_barras:
        dono = db.scalar(
            select(Produto).where(
                Produto.codigo_barras == dados.codigo_barras, Produto.id != (produto_id or 0)
            )
        )
        if dono:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                {
                    "mensagem": f"Código de barras já usado por {dono.nome}",
                    "produto_id": dono.id,
                },
            )
    if dados.codigo_balanca:
        dono = db.scalar(
            select(Produto).where(
                Produto.codigo_balanca == dados.codigo_balanca, Produto.id != (produto_id or 0)
            )
        )
        if dono:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                {
                    "mensagem": f"Código na balança já usado por {dono.nome}",
                    "produto_id": dono.id,
                    "campo": "codigo_balanca",
                },
            )


def _campos_simples(p: Produto, dados: ProdutoAlteracao | ProdutoEntrada) -> None:
    p.nome = dados.nome
    p.categoria_id = dados.categoria_id
    p.unidade_venda = dados.unidade_venda.upper()
    p.estoque_minimo = dados.estoque_minimo
    p.codigo_barras = dados.codigo_barras or None
    p.codigo_balanca = dados.codigo_balanca
    p.ncm = dados.ncm or None
    p.observacoes = dados.observacoes or None


def _travado_e_margem(
    db: Session, p: Produto, travado: bool, margem: Decimal | None, usuario: Usuario
) -> None:
    if travado and p.preco_travado is None:
        p.preco_travado = PrecoTravado(preco=p.preco_venda)
        historico.registrar(
            db, TipoHistorico.PRECO_TRAVADO, f"Preço de {p.nome} travado",
            usuario, entidade="produto", entidade_id=p.id, depois={"preco": p.preco_venda},
        )
    elif not travado and p.preco_travado is not None:
        p.preco_travado = None
        historico.registrar(
            db, TipoHistorico.PRECO_TRAVADO, f"Preço de {p.nome} destravado",
            usuario, entidade="produto", entidade_id=p.id,
        )

    atual = p.margem_individual.percentual if p.margem_individual else None
    if margem != atual:
        if margem is None:
            p.margem_individual = None
        elif p.margem_individual is None:
            p.margem_individual = MargemIndividual(percentual=margem)
        else:
            p.margem_individual.percentual = margem
        historico.registrar(
            db, TipoHistorico.MARGEM_INDIVIDUAL,
            f"Margem individual de {p.nome}: "
            + (f"{margem}%" if margem is not None else "removida (volta à global)"),
            usuario, entidade="produto", entidade_id=p.id,
            antes={"margem": atual}, depois={"margem": margem},
        )


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Código de barras ou da balança já usado") from None


@router.post("", status_code=status.HTTP_201_CREATED)
def criar(dados: ProdutoEntrada, db: DbSession, usuario: UsuarioAtual) -> ProdutoDetalhe:
    _validar(db, dados, None)
    p = Produto(estoque_atual=Decimal("0"), ativo=True, preco_venda=dados.preco_venda)
    _campos_simples(p, dados)
    db.add(p)
    db.flush()
    db.refresh(p, ["categoria", "preco_travado", "margem_individual"])
    restrita.aplicar_marca(db, p, dados.restrita_marca)

    historico.mudar_preco(
        db, p, dados.preco_venda, OrigemPreco.CADASTRO, usuario, cadastro=True
    )
    if dados.estoque_inicial > 0:
        estoque.movimentar(
            db, p, TipoMovimento.SALDO_INICIAL, dados.estoque_inicial, usuario,
            observacao="Cadastro do produto",
        )
    _travado_e_margem(db, p, dados.preco_travado, dados.margem_individual, usuario)
    historico.registrar(
        db, TipoHistorico.CADASTRO_PRODUTO, f"Produto cadastrado: {p.nome}", usuario,
        entidade="produto", entidade_id=p.id,
        depois={"preco_venda": p.preco_venda, "estoque_inicial": dados.estoque_inicial},
    )
    _commit(db)
    return detalhe(p.id, db)


@router.put("/{produto_id}")
def alterar(
    produto_id: int, dados: ProdutoAlteracao, db: DbSession, usuario: UsuarioAtual
) -> ProdutoDetalhe:
    p = buscar_visivel(db, produto_id)
    _validar(db, dados, p.id)

    campos = ("nome", "categoria_id", "unidade_venda", "estoque_minimo", "codigo_barras", "codigo_balanca", "ncm", "observacoes")
    antes = {c: getattr(p, c) for c in campos}
    _campos_simples(p, dados)
    depois = {c: getattr(p, c) for c in campos}
    mudou = {c: (antes[c], depois[c]) for c in campos if antes[c] != depois[c]}
    if "nome" in mudou:  # "WHI SACHE AD ATUM" → "WHISKAS SACHE ADULTO ATUM" ensina WHI e AD
        abreviacao.aprender(db, antes["nome"], depois["nome"])

    marca_antes = restrita.marca_atual(p)
    restrita.aplicar_marca(db, p, dados.restrita_marca)
    if marca_antes != dados.restrita_marca:
        mudou["restrita"] = (marca_antes.value, dados.restrita_marca.value)

    preco_antes = p.preco_venda
    if historico.mudar_preco(db, p, dados.preco_venda, OrigemPreco.MANUAL, usuario):
        historico.registrar(
            db, TipoHistorico.ALTERACAO_PRECO,
            f"Preço de {p.nome} alterado à mão", usuario,
            entidade="produto", entidade_id=p.id,
            antes={"preco_venda": preco_antes}, depois={"preco_venda": p.preco_venda},
        )
    _travado_e_margem(db, p, dados.preco_travado, dados.margem_individual, usuario)
    if mudou:
        historico.registrar(
            db, TipoHistorico.ALTERACAO_PRODUTO, f"Produto alterado: {p.nome}", usuario,
            entidade="produto", entidade_id=p.id,
            antes={k: v[0] for k, v in mudou.items()},
            depois={k: v[1] for k, v in mudou.items()},
        )
    _commit(db)
    return detalhe(p.id, db)


def _mudar_ativo(produto_id: int, ativo: bool, db: Session, usuario: Usuario) -> ProdutoLinha:
    p = buscar_visivel(db, produto_id)
    if p.ativo != ativo:
        p.ativo = ativo
        historico.registrar(
            db, TipoHistorico.ALTERACAO_PRODUTO,
            f"Produto {'reativado' if ativo else 'desativado'}: {p.nome}", usuario,
            entidade="produto", entidade_id=p.id,
            antes={"ativo": not ativo}, depois={"ativo": ativo},
        )
        db.commit()
    return linha(p)


@router.post("/{produto_id}/desativar")
def desativar(produto_id: int, db: DbSession, usuario: UsuarioAtual) -> ProdutoLinha:
    return _mudar_ativo(produto_id, False, db, usuario)


@router.post("/{produto_id}/reativar")
def reativar(produto_id: int, db: DbSession, usuario: UsuarioAtual) -> ProdutoLinha:
    return _mudar_ativo(produto_id, True, db, usuario)
