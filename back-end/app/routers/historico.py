"""H1 — Histórico (imutável): filtros por período, tipo e busca."""

from datetime import date, datetime, time, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import String, cast, func, or_, select

from app.database import DbSession
from app.models import RegistroHistorico, Usuario
from app.models.enums import TipoHistorico
from app.schemas.comum import Pagina
from app.seguranca import usuario_atual

router = APIRouter(prefix="/api/historico", tags=["histórico"], dependencies=[Depends(usuario_atual)])

# Cada tipo filtra por si; "NOTA" junta todos os eventos de nota.
GRUPOS: dict[str, list[TipoHistorico]] = {t.value: [t] for t in TipoHistorico}
GRUPOS["NOTA"] = [TipoHistorico.NOTA_IMPORTADA, TipoHistorico.NOTA_APLICADA, TipoHistorico.NOTA_CONCLUIDA, TipoHistorico.NOTA_REJEITADA]


class RegistroSaida(BaseModel):
    id: int
    tipo: TipoHistorico
    descricao: str
    entidade: str | None
    entidade_id: int | None
    antes: dict[str, Any] | None
    depois: dict[str, Any] | None
    usuario_nome: str | None
    em: datetime
    dia: date  # a tela agrupa por dia


@router.get("")
def listar(
    db: DbSession,
    tipo: Annotated[list[str] | None, Query()] = None,
    de: date | None = None,
    ate: date | None = None,
    q: str | None = None,
    entidade: str | None = None,
    entidade_id: int | None = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=100)] = 30,
) -> Pagina[RegistroSaida]:
    filtros = []
    if tipo:
        tipos = [t for nome in tipo for t in GRUPOS.get(nome, [])]
        filtros.append(RegistroHistorico.tipo.in_(tipos or ["-"]))
    if de:
        filtros.append(RegistroHistorico.em >= datetime.combine(de, time.min))
    if ate:
        filtros.append(RegistroHistorico.em < datetime.combine(ate + timedelta(days=1), time.min))
    if q and q.strip():
        # Procura no texto e nos detalhes (nome do cliente na observação, nomes dos produtos vendidos...).
        termo = q.strip()
        filtros.append(or_(
            RegistroHistorico.descricao.contains(termo, autoescape=True),
            func.lower(cast(RegistroHistorico.depois, String)).contains(termo.lower(), autoescape=True),
        ))
    if entidade:
        filtros.append(RegistroHistorico.entidade == entidade)
    if entidade_id is not None:
        filtros.append(RegistroHistorico.entidade_id == entidade_id)

    total = db.scalar(select(func.count()).select_from(RegistroHistorico).where(*filtros)) or 0
    linhas = db.execute(
        select(RegistroHistorico, func.coalesce(func.nullif(Usuario.nome, ""), Usuario.usuario))
        .outerjoin(Usuario, Usuario.id == RegistroHistorico.usuario_id)
        .where(*filtros)
        .order_by(RegistroHistorico.em.desc(), RegistroHistorico.id.desc())
        .offset((pagina - 1) * por_pagina)
        .limit(por_pagina)
    ).all()
    return Pagina(
        itens=[
            RegistroSaida(
                id=r.id, tipo=r.tipo, descricao=r.descricao, entidade=r.entidade, entidade_id=r.entidade_id,
                antes=r.antes, depois=r.depois, usuario_nome=nome, em=r.em, dia=r.em.date(),
            )
            for r, nome in linhas
        ],
        total=total, pagina=pagina, por_pagina=por_pagina,
    )

