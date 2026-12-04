"""C2, abas "Preços travados" e "Margens individuais"."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import DbSession
from app.models import MargemIndividual, PrecoTravado, Produto
from app.models.enums import TipoHistorico
from app.routers.produtos import buscar_visivel
from app.schemas.produto import (
    MargemEntrada,
    MargemSaida,
    MargemValor,
    TravadoSaida,
    TravarEntrada,
)
from app.seguranca import UsuarioAtual, usuario_atual
from app.servicos import historico, restrita

router = APIRouter(prefix="/api", tags=["preços"], dependencies=[Depends(usuario_atual)])


def _busca(consulta, q: str | None):
    if q and q.strip():
        consulta = consulta.where(Produto.nome.contains(q.strip(), autoescape=True))
    return consulta


def _visiveis(db: Session, consulta):
    # Na lista de Configurações, o restrito aparece só se a opção de C8 estiver ligada.
    return consulta if restrita.mostrar_restritos(db) else consulta.where(Produto.restrita.is_(False))


# --- Preços travados ---


@router.get("/precos-travados")
def listar_travados(
    db: DbSession, q: Annotated[str | None, Query(max_length=120)] = None
) -> list[TravadoSaida]:
    consulta = _busca(select(PrecoTravado, Produto.nome).join(Produto), q)
    consulta = _visiveis(db, consulta).order_by(Produto.nome)
    return [
        TravadoSaida(produto_id=t.produto_id, produto_nome=nome, preco=t.preco, travado_em=t.travado_em)
        for t, nome in db.execute(consulta)
    ]


@router.post("/precos-travados", status_code=status.HTTP_201_CREATED)
def travar(dados: TravarEntrada, db: DbSession, usuario: UsuarioAtual) -> TravadoSaida:
    """"Travar produto…": trava no preço atual."""
    p = buscar_visivel(db, dados.produto_id)
    if p.preco_travado is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Este produto já está travado")
    p.preco_travado = PrecoTravado(preco=p.preco_venda)
    historico.registrar(
        db, TipoHistorico.PRECO_TRAVADO, f"Preço de {p.nome} travado", usuario,
        entidade="produto", entidade_id=p.id, depois={"preco": p.preco_venda},
    )
    db.commit()
    t = p.preco_travado
    return TravadoSaida(produto_id=p.id, produto_nome=p.nome, preco=t.preco, travado_em=t.travado_em)


@router.delete("/precos-travados/{produto_id}", status_code=status.HTTP_204_NO_CONTENT)
def destravar(produto_id: int, db: DbSession, usuario: UsuarioAtual) -> None:
    p = buscar_visivel(db, produto_id)
    if p.preco_travado is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Este produto não está travado")
    p.preco_travado = None
    historico.registrar(
        db, TipoHistorico.PRECO_TRAVADO, f"Preço de {p.nome} destravado", usuario,
        entidade="produto", entidade_id=p.id,
    )
    db.commit()


# --- Margens individuais ---


def _margem_saida(p: Produto) -> MargemSaida:
    m = p.margem_individual
    assert m is not None
    return MargemSaida(
        produto_id=p.id, produto_nome=p.nome, percentual=m.percentual,
        preco_atual=p.preco_venda, definida_em=m.definida_em,
    )


@router.get("/margens-individuais")
def listar_margens(
    db: DbSession, q: Annotated[str | None, Query(max_length=120)] = None
) -> list[MargemSaida]:
    consulta = _busca(select(MargemIndividual, Produto).join(Produto), q)
    consulta = _visiveis(db, consulta).order_by(Produto.nome)
    return [
        MargemSaida(
            produto_id=p.id, produto_nome=p.nome, percentual=m.percentual,
            preco_atual=p.preco_venda, definida_em=m.definida_em,
        )
        for m, p in db.execute(consulta)
    ]


def _definir(db: Session, produto_id: int, percentual, usuario, criar: bool) -> MargemSaida:
    p = buscar_visivel(db, produto_id)
    atual = p.margem_individual.percentual if p.margem_individual else None
    if criar and atual is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Este produto já tem margem individual")
    if not criar and atual is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Este produto não tem margem individual")
    if p.margem_individual is None:
        p.margem_individual = MargemIndividual(percentual=percentual)
    else:
        p.margem_individual.percentual = percentual
    historico.registrar(
        db, TipoHistorico.MARGEM_INDIVIDUAL, f"Margem individual de {p.nome}: {percentual}%",
        usuario, entidade="produto", entidade_id=p.id,
        antes={"margem": atual}, depois={"margem": percentual},
    )
    db.commit()
    db.refresh(p.margem_individual)
    return _margem_saida(p)


@router.post("/margens-individuais", status_code=status.HTTP_201_CREATED)
def adicionar_margem(dados: MargemEntrada, db: DbSession, usuario: UsuarioAtual) -> MargemSaida:
    return _definir(db, dados.produto_id, dados.percentual, usuario, criar=True)


@router.put("/margens-individuais/{produto_id}")
def editar_margem(
    produto_id: int, dados: MargemValor, db: DbSession, usuario: UsuarioAtual
) -> MargemSaida:
    return _definir(db, produto_id, dados.percentual, usuario, criar=False)


@router.delete("/margens-individuais/{produto_id}", status_code=status.HTTP_204_NO_CONTENT)
def remover_margem(produto_id: int, db: DbSession, usuario: UsuarioAtual) -> None:
    """Remover devolve o produto à margem global."""
    p = buscar_visivel(db, produto_id)
    if p.margem_individual is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Este produto não tem margem individual")
    atual = p.margem_individual.percentual
    p.margem_individual = None
    historico.registrar(
        db, TipoHistorico.MARGEM_INDIVIDUAL,
        f"Margem individual de {p.nome} removida (volta à global)", usuario,
        entidade="produto", entidade_id=p.id, antes={"margem": atual}, depois={"margem": None},
    )
    db.commit()
