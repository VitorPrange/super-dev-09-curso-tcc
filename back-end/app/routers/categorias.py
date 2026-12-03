from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.database import DbSession
from app.models import Categoria, Produto
from app.schemas import CategoriaAlteracao, CategoriaEntrada, CategoriaSaida
from app.seguranca import usuario_atual

router = APIRouter(
    prefix="/api/categorias", tags=["categorias"], dependencies=[Depends(usuario_atual)]
)

NOME_REPETIDO = "Já existe uma categoria com esse nome"


def _qtd_produtos(db: DbSession, categoria_id: int) -> int:
    return db.scalar(
        select(func.count(Produto.id)).where(Produto.categoria_id == categoria_id)
    ) or 0


def _saida(db: DbSession, c: Categoria) -> CategoriaSaida:
    return CategoriaSaida(id=c.id, nome=c.nome, ativa=c.ativa, qtd_produtos=_qtd_produtos(db, c.id))


def _buscar(db: DbSession, categoria_id: int) -> Categoria:
    categoria = db.get(Categoria, categoria_id)
    if categoria is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoria não encontrada")
    return categoria


def _commit_ou_nome_repetido(db: DbSession) -> None:
    # O índice único do banco é a garantia; a collation do MySQL já trata
    # "Sementes" e "sementes" (e acentos) como o mesmo nome.
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, NOME_REPETIDO) from None


@router.get("")
def listar(db: DbSession, incluir_inativas: bool = False) -> list[CategoriaSaida]:
    """C3: nome e nº de produtos, em ordem alfabética."""
    qtd = func.count(Produto.id).label("qtd")
    consulta = (
        select(Categoria, qtd)
        .outerjoin(Produto, Produto.categoria_id == Categoria.id)
        .group_by(Categoria.id)
        .order_by(Categoria.nome)
    )
    if not incluir_inativas:
        consulta = consulta.where(Categoria.ativa.is_(True))
    return [
        CategoriaSaida(id=c.id, nome=c.nome, ativa=c.ativa, qtd_produtos=n)
        for c, n in db.execute(consulta)
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def criar(dados: CategoriaEntrada, db: DbSession) -> CategoriaSaida:
    categoria = Categoria(nome=dados.nome, ativa=True)
    db.add(categoria)
    _commit_ou_nome_repetido(db)
    return _saida(db, categoria)


@router.put("/{categoria_id}")
def alterar(categoria_id: int, dados: CategoriaAlteracao, db: DbSession) -> CategoriaSaida:
    categoria = _buscar(db, categoria_id)
    if dados.nome is not None:
        categoria.nome = dados.nome
    if dados.ativa is not None:
        categoria.ativa = dados.ativa
    _commit_ou_nome_repetido(db)
    return _saida(db, categoria)


@router.delete("/{categoria_id}", status_code=status.HTTP_204_NO_CONTENT)
def excluir(categoria_id: int, db: DbSession) -> None:
    categoria = _buscar(db, categoria_id)
    if _qtd_produtos(db, categoria_id) > 0:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Categoria com produtos não pode ser excluída"
        )
    db.delete(categoria)
    db.commit()
