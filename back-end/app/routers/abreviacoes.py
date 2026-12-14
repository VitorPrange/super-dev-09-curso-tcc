"""Abreviações aprendidas (Configurações > Abreviações): ver, ensinar uma à mão e apagar uma errada."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select

from app.database import DbSession
from app.models import Abreviacao
from app.seguranca import usuario_atual

router = APIRouter(prefix="/api/abreviacoes", tags=["abreviações"], dependencies=[Depends(usuario_atual)])


class AbreviacaoSaida(BaseModel):
    id: int
    curta: str
    longa: str
    vezes: int


class AbreviacaoEntrada(BaseModel):
    curta: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[^\W\d_]{1,20}$")]
    longa: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=60)]


def _saida(a: Abreviacao) -> AbreviacaoSaida:
    return AbreviacaoSaida(id=a.id, curta=a.curta, longa=a.longa, vezes=a.vezes)


@router.get("")
def listar(db: DbSession) -> list[AbreviacaoSaida]:
    return [_saida(a) for a in db.scalars(select(Abreviacao).order_by(Abreviacao.curta))]


@router.post("", status_code=status.HTTP_201_CREATED)
def ensinar(dados: AbreviacaoEntrada, db: DbSession) -> AbreviacaoSaida:
    """Cria ou troca: ensinar a mesma abreviação de novo muda a palavra."""
    a = db.scalar(select(Abreviacao).where(Abreviacao.curta == dados.curta))
    if a is None:
        a = Abreviacao(curta=dados.curta, longa=dados.longa, vezes=1)
        db.add(a)
    else:
        a.longa = dados.longa
    db.commit()
    return _saida(a)


@router.delete("/{abreviacao_id}", status_code=status.HTTP_204_NO_CONTENT)
def apagar(abreviacao_id: int, db: DbSession) -> None:
    """Só um atalho de sugestão (como o vínculo): apagar não muda nenhum produto."""
    a = db.get(Abreviacao, abreviacao_id)
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Abreviação não encontrada")
    db.delete(a)
    db.commit()
