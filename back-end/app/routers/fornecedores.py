"""S1 (lista) e S2 (detalhe) de fornecedores. O fornecedor nasce sozinho na primeira nota do emitente."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import func, or_, select

from app.database import DbSession
from app.models import Fornecedor, Nota, Parcela, Produto, Vinculo
from app.models.enums import EstadoNota, SituacaoParcela, TipoHistorico
from app.routers.financeiro import ContaSaida, contas_saida
from app.schemas.comum import CustoJson, Pagina
from app.seguranca import UsuarioAtual, usuario_atual
from app.servicos import historico, restrita

router = APIRouter(prefix="/api/fornecedores", tags=["fornecedores"], dependencies=[Depends(usuario_atual)])


class FornecedorLinha(BaseModel):
    id: int
    nome: str
    apelido: str | None
    cnpj: str
    produtos_vinculados: int
    notas: int
    ultima_nota_id: int | None
    ultima_nota_numero: str | None
    ultima_nota_em: datetime | None
    primeira_nota_em: datetime | None
    contas_abertas: int  # centavos
    proximo_vencimento: date | None


def _conta_aberta_do(fornecedor_id):
    return (
        select((Parcela.valor - func.coalesce(Parcela.valor_pago, 0)).label("valor"), Parcela.vencimento)  # só o que falta
        .outerjoin(Nota, Nota.id == Parcela.nota_id)
        .where(Parcela.situacao == SituacaoParcela.ABERTA,
               func.coalesce(Parcela.fornecedor_id, Nota.fornecedor_id) == fornecedor_id)
    )


def _linhas(db, fornecedores: list[Fornecedor]) -> list[FornecedorLinha]:
    saida = []
    for f in fornecedores:
        vinculados = db.scalar(select(func.count(func.distinct(Vinculo.produto_id))).where(Vinculo.fornecedor_id == f.id)) or 0
        notas = select(Nota).where(Nota.fornecedor_id == f.id, Nota.descartada_em.is_(None))
        qtd_notas = db.scalar(select(func.count()).select_from(notas.subquery())) or 0
        ultima = db.scalar(notas.order_by(Nota.emitida_em.desc(), Nota.id.desc()).limit(1))
        primeira = db.scalar(select(func.min(Nota.emitida_em)).where(Nota.fornecedor_id == f.id, Nota.descartada_em.is_(None)))
        abertas = _conta_aberta_do(f.id).subquery()
        valor, proximo = db.execute(select(func.coalesce(func.sum(abertas.c.valor), 0), func.min(abertas.c.vencimento))).one()
        saida.append(FornecedorLinha(
            id=f.id, nome=f.nome, apelido=f.apelido, cnpj=f.cnpj, produtos_vinculados=vinculados, notas=qtd_notas,
            ultima_nota_id=ultima.id if ultima else None, ultima_nota_numero=ultima.numero if ultima else None,
            ultima_nota_em=(ultima.emitida_em or ultima.recebida_em) if ultima else None, primeira_nota_em=primeira,
            contas_abertas=int(valor), proximo_vencimento=proximo,
        ))
    return saida


@router.get("")
def listar(
    db: DbSession,
    q: str | None = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=100)] = 50,
) -> Pagina[FornecedorLinha]:
    filtros = []
    if q and q.strip():
        termo = q.strip()
        digitos = "".join(c for c in termo if c.isdigit())
        opcoes = [Fornecedor.nome.contains(termo, autoescape=True), Fornecedor.apelido.contains(termo, autoescape=True)]
        if digitos:
            opcoes.append(Fornecedor.cnpj.contains(digitos))
        filtros.append(or_(*opcoes))
    total = db.scalar(select(func.count(Fornecedor.id)).where(*filtros)) or 0
    fs = list(db.scalars(
        select(Fornecedor).where(*filtros)
        .order_by(func.coalesce(Fornecedor.apelido, Fornecedor.nome))
        .offset((pagina - 1) * por_pagina).limit(por_pagina)
    ))
    return Pagina(itens=_linhas(db, fs), total=total, pagina=pagina, por_pagina=por_pagina)


def _fornecedor(db, fornecedor_id: int) -> Fornecedor:
    f = db.get(Fornecedor, fornecedor_id)
    if f is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fornecedor não encontrado")
    return f


@router.get("/{fornecedor_id}")
def detalhe(fornecedor_id: int, db: DbSession) -> FornecedorLinha:
    return _linhas(db, [_fornecedor(db, fornecedor_id)])[0]


class Apelido(BaseModel):
    apelido: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, max_length=60)] | None


@router.patch("/{fornecedor_id}")
def renomear(fornecedor_id: int, dados: Apelido, db: DbSession, usuario: UsuarioAtual) -> FornecedorLinha:
    f = _fornecedor(db, fornecedor_id)
    novo = dados.apelido or None
    if novo != f.apelido:
        historico.registrar(
            db, TipoHistorico.CONFIGURACAO, f"Apelido do fornecedor {f.nome} alterado", usuario,
            entidade="fornecedor", entidade_id=f.id, antes={"apelido": f.apelido}, depois={"apelido": novo},
        )
        f.apelido = novo
        db.commit()
    return _linhas(db, [f])[0]


class VinculoSaida(BaseModel):
    id: int
    codigo_fornecedor: str
    produto_id: int
    produto_nome: str
    unidade_venda: str
    fator_conversao: CustoJson
    ultimo_custo: CustoJson | None


def _vinculo_saida(v: Vinculo) -> VinculoSaida:
    return VinculoSaida(
        id=v.id, codigo_fornecedor=v.codigo_fornecedor, produto_id=v.produto_id, produto_nome=v.produto.nome,
        unidade_venda=v.produto.unidade_venda, fator_conversao=v.fator_conversao, ultimo_custo=v.ultimo_custo,
    )


@router.get("/{fornecedor_id}/vinculos")
def vinculos(fornecedor_id: int, db: DbSession) -> list[VinculoSaida]:
    _fornecedor(db, fornecedor_id)
    filtros = [Vinculo.fornecedor_id == fornecedor_id]
    if not restrita.mostrar_restritos(db):
        filtros.append(Produto.restrita.is_(False))
    vs = db.scalars(select(Vinculo).join(Produto, Produto.id == Vinculo.produto_id).where(*filtros).order_by(Produto.nome))
    return [_vinculo_saida(v) for v in vs]


class Fator(BaseModel):
    fator_conversao: Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=4)]


def _vinculo(db, fornecedor_id: int, vinculo_id: int) -> Vinculo:
    v = db.get(Vinculo, vinculo_id)
    if v is None or v.fornecedor_id != fornecedor_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vínculo não encontrado")
    return v


@router.patch("/{fornecedor_id}/vinculos/{vinculo_id}")
def editar_fator(fornecedor_id: int, vinculo_id: int, dados: Fator, db: DbSession, usuario: UsuarioAtual) -> VinculoSaida:
    """Vale para as próximas notas; o que já entrou no estoque não muda."""
    v = _vinculo(db, fornecedor_id, vinculo_id)
    if dados.fator_conversao != v.fator_conversao:
        historico.registrar(
            db, TipoHistorico.ALTERACAO_PRODUTO,
            f"Fator do código {v.codigo_fornecedor} ({v.fornecedor.apelido or v.fornecedor.nome}) alterado", usuario,
            entidade="produto", entidade_id=v.produto_id,
            antes={"fator": str(v.fator_conversao)}, depois={"fator": str(dados.fator_conversao)},
        )
        v.fator_conversao = dados.fator_conversao
        db.commit()
    return _vinculo_saida(v)


@router.delete("/{fornecedor_id}/vinculos/{vinculo_id}", status_code=status.HTTP_204_NO_CONTENT)
def remover_vinculo(fornecedor_id: int, vinculo_id: int, db: DbSession, usuario: UsuarioAtual) -> None:
    """O vínculo é só um atalho para a próxima nota: removê-lo não mexe em estoque nem em notas passadas.
    Na próxima nota, o código volta a aparecer como "produto novo"."""
    v = _vinculo(db, fornecedor_id, vinculo_id)
    historico.registrar(
        db, TipoHistorico.ALTERACAO_PRODUTO,
        f"Vínculo {v.codigo_fornecedor} ({v.fornecedor.apelido or v.fornecedor.nome}) removido de {v.produto.nome}", usuario,
        entidade="produto", entidade_id=v.produto_id,
        antes={"codigo_fornecedor": v.codigo_fornecedor, "fator": str(v.fator_conversao)},
    )
    db.delete(v)
    db.commit()


class NotaDoFornecedor(BaseModel):
    id: int
    numero: str | None
    emitida_em: datetime | None
    recebida_em: datetime
    estado: EstadoNota
    valor_total: int | None


@router.get("/{fornecedor_id}/notas")
def notas(fornecedor_id: int, db: DbSession) -> list[NotaDoFornecedor]:
    _fornecedor(db, fornecedor_id)
    ns = db.scalars(
        select(Nota).where(Nota.fornecedor_id == fornecedor_id, Nota.descartada_em.is_(None))
        .order_by(Nota.emitida_em.desc(), Nota.id.desc()).limit(200)
    )
    return [NotaDoFornecedor(id=n.id, numero=n.numero, emitida_em=n.emitida_em, recebida_em=n.recebida_em,
                             estado=n.estado, valor_total=n.valor_total) for n in ns]


@router.get("/{fornecedor_id}/contas")
def contas(fornecedor_id: int, db: DbSession) -> list[ContaSaida]:
    _fornecedor(db, fornecedor_id)
    ps = list(db.scalars(
        select(Parcela).outerjoin(Nota, Nota.id == Parcela.nota_id)
        .where(Parcela.situacao.in_((SituacaoParcela.ABERTA, SituacaoParcela.PAGA)),
               func.coalesce(Parcela.fornecedor_id, Nota.fornecedor_id) == fornecedor_id)
        .order_by(Parcela.vencimento.desc(), Parcela.id.desc()).limit(200)
    ))
    return contas_saida(db, ps)
