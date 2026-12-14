from datetime import date, datetime, time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.database import DbSession
from app.models import Fornecedor, ItemNota, Nota, PrecoHistorico, Produto
from app.models.enums import EstadoNota, Manifestacao, OrigemPreco, TipoHistorico
from app.schemas.comum import Pagina
from app.schemas.nota import (
    ItemNotaSaida,
    NotaDetalhe,
    NotaLinha,
    ParcelaSaida,
    ResultadoImportacao,
    ResumoNotas,
)
from app.seguranca import UsuarioAtual, usuario_atual
from app.servicos import historico, importacao

router = APIRouter(prefix="/api/notas", tags=["notas"], dependencies=[Depends(usuario_atual)])

PENDENTES = (EstadoNota.AGUARDANDO_CIENCIA, EstadoNota.AGUARDANDO_APROVACAO, EstadoNota.RASCUNHO)
MAX_ARQUIVOS = 50


@router.post("/importar")
async def importar(
    arquivos: list[UploadFile], db: DbSession, usuario: UsuarioAtual
) -> list[ResultadoImportacao]:
    """N5. Vários arquivos de uma vez; cada um volta com Pronta, Duplicada ou Erro."""
    if len(arquivos) > MAX_ARQUIVOS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Envie no máximo {MAX_ARQUIVOS} arquivos por vez")
    resultados = []
    for arq in arquivos:
        conteudo = await arq.read()
        r = importacao.importar(db, arq.filename or "sem-nome.xml", conteudo, usuario)
        resultados.append(ResultadoImportacao(**vars(r)))
    return resultados


def _qtd_itens():
    return (
        select(func.count(ItemNota.id)).where(ItemNota.nota_id == Nota.id).scalar_subquery()
    )


def _linha(n: Nota, fornecedor: str | None, qtd: int) -> NotaLinha:
    return NotaLinha(
        id=n.id, chave=n.chave, numero=n.numero, serie=n.serie,
        fornecedor_id=n.fornecedor_id, fornecedor_nome=fornecedor or n.emitente_nome,
        valor_total=n.valor_total, emitida_em=n.emitida_em, recebida_em=n.recebida_em,
        origem=n.origem, estado=n.estado, manifestacao=n.manifestacao, qtd_itens=qtd,
        aberta=n.aberta_em is not None, aviso=n.aviso,
        erro_codigo=n.erro_codigo, erro_detalhe=n.erro_detalhe, cancelada_em=n.cancelada_em,
    )


def _consulta_base() -> Select:
    nome = func.coalesce(Fornecedor.apelido, Fornecedor.nome)
    return (
        select(Nota, nome, _qtd_itens())
        .outerjoin(Fornecedor, Fornecedor.id == Nota.fornecedor_id)
        .where(Nota.descartada_em.is_(None))
    )


@router.get("")
def listar(
    db: DbSession,
    estado: Annotated[list[EstadoNota] | None, Query()] = None,
    pendentes: bool = False,
    manifestacao_pendente: bool = False,
    de: date | None = None,
    ate: date | None = None,
    q: Annotated[str | None, Query(max_length=60)] = None,
    fornecedor_id: int | None = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=200)] = 25,
) -> Pagina[NotaLinha]:
    """Lista de notas: filtro por estado, período de recebimento e busca
    (número, chave ou fornecedor). Mais recentes primeiro.

    `estado`, `pendentes` e `manifestacao_pendente` somam: a nota aparece se bater com qualquer um dos marcados."""
    consulta = _consulta_base()
    situacoes = []
    if estado:
        situacoes.append(Nota.estado.in_(estado))
    if pendentes:
        situacoes.append(Nota.estado.in_(PENDENTES))
    if manifestacao_pendente:
        situacoes.append(Nota.manifestacao == Manifestacao.CIENCIA)
    if situacoes:
        consulta = consulta.where(or_(*situacoes))
    if de:
        consulta = consulta.where(Nota.recebida_em >= datetime.combine(de, time.min))
    if ate:
        consulta = consulta.where(Nota.recebida_em <= datetime.combine(ate, time.max))
    if fornecedor_id:
        consulta = consulta.where(Nota.fornecedor_id == fornecedor_id)
    if q and (termo := q.strip()):
        consulta = consulta.where(
            or_(
                Nota.numero == termo.lstrip("0"),
                Nota.chave == termo,
                Fornecedor.nome.contains(termo, autoescape=True),
                Fornecedor.apelido.contains(termo, autoescape=True),
                Nota.emitente_nome.contains(termo, autoescape=True),
            )
        )
    total = db.scalar(select(func.count()).select_from(consulta.subquery())) or 0
    linhas = db.execute(
        consulta.order_by(Nota.recebida_em.desc(), Nota.id.desc())
        .offset((pagina - 1) * por_pagina).limit(por_pagina)
    )
    return Pagina(
        itens=[_linha(n, f, qtd) for n, f, qtd in linhas],
        total=total, pagina=pagina, por_pagina=por_pagina,
    )


@router.get("/resumo")
def resumo(db: DbSession) -> ResumoNotas:
    contagem = dict(
        db.execute(
            select(Nota.estado, func.count()).where(Nota.descartada_em.is_(None)).group_by(Nota.estado)
        ).all()
    )
    por_estado = {e: contagem.get(e, 0) for e in EstadoNota}
    nao_abertas = db.scalar(
        select(func.count()).where(Nota.estado.in_(PENDENTES), Nota.aberta_em.is_(None))
    ) or 0
    manif = db.scalar(select(func.count()).where(Nota.manifestacao == Manifestacao.CIENCIA)) or 0
    return ResumoNotas(
        por_estado=por_estado,
        pendentes=sum(por_estado[e] for e in PENDENTES),
        nao_abertas=nao_abertas,
        manifestacao_pendente=manif,
    )


def buscar(db: Session, nota_id: int) -> Nota:
    nota = db.scalar(
        select(Nota)
        .where(Nota.id == nota_id)
        .options(selectinload(Nota.itens), selectinload(Nota.parcelas), selectinload(Nota.fornecedor))
    )
    if nota is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nota não encontrada")
    return nota


def detalhe_de(n: Nota) -> NotaDetalhe:
    f = n.fornecedor
    base = _linha(n, (f.apelido or f.nome) if f else None, len(n.itens))
    return NotaDetalhe(
        **base.model_dump(),
        emitente_documento=n.emitente_documento,
        destinatario_documento=n.destinatario_documento,
        autorizada_em=n.autorizada_em,
        protocolo=n.protocolo,
        valor_produtos=n.valor_produtos,
        arquivo_nome=n.arquivo_nome,
        duplicada_de_id=n.duplicada_de_id,
        margem_nota=n.margem_nota,
        ciencia_em=n.ciencia_em,
        decidida_em=n.decidida_em,
        etiquetas_concluidas_em=n.etiquetas_concluidas_em,
        itens=[ItemNotaSaida.model_validate(i) for i in n.itens],
        parcelas=[ParcelaSaida.model_validate(p) for p in n.parcelas],
    )


@router.get("/{nota_id}")
def detalhe(nota_id: int, db: DbSession) -> NotaDetalhe:
    return detalhe_de(buscar(db, nota_id))


@router.get("/{nota_id}/xml")
def baixar_xml(nota_id: int, db: DbSession) -> Response:
    """N4, "Baixar XML": devolve o arquivo guardado na nota."""
    nota = db.get(Nota, nota_id)
    if nota is None or not nota.xml:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "XML não encontrado")
    nome = f"NFe{nota.chave}.xml" if nota.chave else (nota.arquivo_nome or f"nota-{nota.id}.xml")
    return Response(
        content=nota.xml.encode("utf-8"),
        media_type="application/xml",
        headers={"Content-Disposition": f'attachment; filename="{nome}"'},
    )


@router.post("/{nota_id}/descartar", status_code=status.HTTP_204_NO_CONTENT)
def descartar(nota_id: int, db: DbSession) -> None:
    """N6, "Descartar": só nota com erro. Ela some das listas, mas fica no banco."""
    nota = db.get(Nota, nota_id)
    if nota is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nota não encontrada")
    if nota.estado is not EstadoNota.COM_ERRO:
        raise HTTPException(status.HTTP_409_CONFLICT, "Só nota com erro pode ser descartada")
    nota.descartada_em = datetime.now()
    db.commit()


# --- Desfazer preços desta nota (página da nota) -----------------------------------------


class PrecoDesfazer(BaseModel):
    produto_id: int
    nome: str
    preco_antes: int  # o preço de antes da nota, que volta
    preco_da_nota: int  # o preço que a nota colocou
    preco_atual: int
    pode: bool  # False: o preço já foi mudado de novo depois da nota (não mexo)


class DesfazerPrecos(BaseModel):
    itens: list[PrecoDesfazer]
    total_pode: int


def _precos_da_nota(db: Session, nota: Nota) -> DesfazerPrecos:
    """Produtos que já existiam e mudaram de preço por esta nota. Produto novo não tem "preço de antes"."""
    if nota.estado not in (EstadoNota.APLICADA, EstadoNota.CONCLUIDA):
        raise HTTPException(status.HTTP_409_CONFLICT, "Só dá para desfazer preços de nota já confirmada")
    mudancas = db.scalars(
        select(PrecoHistorico)
        .where(PrecoHistorico.nota_id == nota.id, PrecoHistorico.origem == OrigemPreco.NOTA,
               PrecoHistorico.preco_anterior.is_not(None))
        .order_by(PrecoHistorico.id)
    ).all()
    itens = []
    for m in mudancas:
        p = db.get(Produto, m.produto_id)
        if p is None or m.preco_anterior is None:
            continue
        itens.append(PrecoDesfazer(
            produto_id=p.id, nome=p.nome, preco_antes=m.preco_anterior, preco_da_nota=m.preco_novo,
            preco_atual=p.preco_venda, pode=p.preco_venda == m.preco_novo != m.preco_anterior,
        ))
    return DesfazerPrecos(itens=itens, total_pode=sum(i.pode for i in itens))


@router.get("/{nota_id}/desfazer-precos")
def previa_desfazer_precos(nota_id: int, db: DbSession) -> DesfazerPrecos:
    return _precos_da_nota(db, buscar(db, nota_id))


@router.post("/{nota_id}/desfazer-precos")
def desfazer_precos(nota_id: int, db: DbSession, usuario: UsuarioAtual) -> DesfazerPrecos:
    """Volta ao preço de antes os produtos que esta nota mudou (ex.: esqueceu de trocar a margem).
    Produto cujo preço já mudou de novo depois fica como está. Tudo vai para o histórico."""
    nota = buscar(db, nota_id)
    previa = _precos_da_nota(db, nota)
    voltaram = [i for i in previa.itens if i.pode]
    if not voltaram:
        raise HTTPException(status.HTTP_409_CONFLICT, "Nenhum preço desta nota para desfazer")
    for i in voltaram:
        p = db.get(Produto, i.produto_id)
        assert p is not None
        historico.mudar_preco(db, p, i.preco_antes, OrigemPreco.MANUAL, usuario, nota_id=nota.id)
    numero = historico.nome_nota(nota)
    historico.registrar(
        db, TipoHistorico.ALTERACAO_PRECO,
        f"Preços da {numero} desfeitos ({len(voltaram)} {'produto' if len(voltaram) == 1 else 'produtos'})",
        usuario, entidade="nota", entidade_id=nota.id,
        antes={i.nome: i.preco_da_nota for i in voltaram}, depois={i.nome: i.preco_antes for i in voltaram},
    )
    db.commit()
    return _precos_da_nota(db, nota)
