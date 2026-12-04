"""Início (4.1, X2) e o sino do topo (X4). Tudo calculado no banco da loja:
abrir o sistema não consulta a SEFAZ (3.9)."""

from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import DbSession
from app.models import Categoria, Configuracao, EstadoSefaz, Nota, Parcela, Produto, Usuario
from app.models.enums import EstadoNota, Manifestacao, SituacaoParcela
from app.routers.historico import RegistroSaida
from app.routers.historico import listar as listar_historico
from app.routers.notas import PENDENTES, _consulta_base, _linha
from app.schemas.comum import CustoJson, Percentual, Qtd
from app.schemas.nota import NotaLinha
from app.seguranca import UsuarioAtual, usuario_atual
from app.servicos import restrita
from app.servicos.analise import analisar, carregar_nota
from app.servicos.preco import EstadoItem, arredondar, preco_pela_margem

router = APIRouter(prefix="/api", tags=["início e avisos"], dependencies=[Depends(usuario_atual)])

# PLACEHOLDER (mapa 2.3): prazo da manifestação final. As fontes divergem (90 ou 180 dias);
# o mapa usa 90 dias a partir da autorização como alerta conservador.
PRAZO_MANIFESTACAO = timedelta(days=90)


def _produtos_visiveis(db: Session):
    q = select(Produto).where(Produto.ativo.is_(True))
    if not restrita.mostrar_restritos(db):
        q = q.where(Produto.restrita.is_(False))
    return q


class Cartoes(BaseModel):
    produtos: int
    notas_novas: int  # aguardando ciência, aprovação ou rascunho
    propostas_preco: int  # novos + preços alterados das notas pendentes
    baixo_estoque: int  # baixo ou sem estoque
    etiquetas_pendentes: int
    manifestacoes_pendentes: int
    manifestacao_prazo: date | None
    contas_7_dias: int
    contas_7_dias_valor: int
    contas_atrasadas: int


class EstoqueAtencao(BaseModel):
    id: int
    nome: str
    unidade_venda: str
    estoque_atual: Qtd
    estoque_minimo: Qtd


class Margem(BaseModel):
    percentual: Percentual
    arredondar: bool
    exemplo_custo: CustoJson
    exemplo_calculado: int
    exemplo_final: int


class Passos(BaseModel):
    """X2: checklist do primeiro acesso."""

    loja: bool  # nome da loja preenchido (vem do cadastro)
    margem: bool  # margem global salva ao menos uma vez em Configurações > Preços
    categorias: bool  # ao menos uma categoria ativa (o cadastro de produto pede uma)
    nota: bool  # ao menos uma nota importada sem erro


class Inicio(BaseModel):
    primeiro_acesso: bool  # X2: sem produtos e sem notas
    passos: Passos
    nome_usuario: str
    cartoes: Cartoes
    ultima_nota: NotaLinha | None
    importada_por: str | None
    outras_pendentes: int
    margem: Margem
    atencao_estoque: list[EstoqueAtencao]
    atividade: list[RegistroSaida]


def _propostas(db: Session, notas: list[Nota]) -> int:
    """I-1: soma das propostas (novos + aumentos + reduções) das notas com itens."""
    total = 0
    for n in notas:
        if n.estado not in (EstadoNota.AGUARDANDO_APROVACAO, EstadoNota.RASCUNHO):
            continue
        nota = carregar_nota(db, n.id)
        if nota is None:
            continue
        a = analisar(db, nota)
        total += sum(
            1 for i in a.itens if i.sugestao.estado in (EstadoItem.NOVO, EstadoItem.AUMENTO, EstadoItem.REDUCAO)
        )
    return total


def _baixo(q):
    return q.where(Produto.estoque_atual <= Produto.estoque_minimo)


@router.get("/inicio")
def inicio(db: DbSession, usuario: UsuarioAtual) -> Inicio:
    config = db.get(Configuracao, 1)
    assert config is not None
    hoje = date.today()

    visiveis = _produtos_visiveis(db).subquery()
    n_produtos = db.scalar(select(func.count()).select_from(visiveis)) or 0
    n_baixo = db.scalar(
        select(func.count()).select_from(visiveis).where(visiveis.c.estoque_atual <= visiveis.c.estoque_minimo)
    ) or 0
    pendentes = list(db.scalars(
        select(Nota).where(Nota.estado.in_(PENDENTES), Nota.descartada_em.is_(None)).order_by(Nota.recebida_em.desc())
    ))
    n_notas = db.scalar(select(func.count()).select_from(Nota).where(Nota.estado != EstadoNota.COM_ERRO)) or 0

    manif = db.execute(
        select(func.count(), func.min(func.coalesce(Nota.autorizada_em, Nota.recebida_em)))
        .where(Nota.manifestacao == Manifestacao.CIENCIA)
    ).one()
    parcelas_7 = db.execute(
        select(func.count(), func.coalesce(func.sum(Parcela.valor - func.coalesce(Parcela.valor_pago, 0)), 0)).where(
            Parcela.situacao == SituacaoParcela.ABERTA, Parcela.vencimento >= hoje,
            Parcela.vencimento <= hoje + timedelta(days=7),
        )
    ).one()
    atrasadas = db.scalar(
        select(func.count()).select_from(Parcela).where(
            Parcela.situacao == SituacaoParcela.ABERTA, Parcela.vencimento < hoje
        )
    ) or 0

    ultima = None
    importada_por = None
    if pendentes:
        n, forn, qtd = db.execute(_consulta_base().where(Nota.id == pendentes[0].id)).one()
        ultima = _linha(n, forn, qtd)
        if n.importada_por_id:
            u = db.get(Usuario, n.importada_por_id)
            importada_por = (u.nome or u.usuario) if u else None

    custo = 75  # I-9: exemplo que mostra o efeito do arredondamento
    calculado = preco_pela_margem(Decimal(custo), config.margem_global)
    atencao = db.scalars(
        _baixo(_produtos_visiveis(db)).order_by(Produto.estoque_atual - Produto.estoque_minimo, Produto.nome).limit(5)
    ).all()

    return Inicio(
        primeiro_acesso=n_produtos == 0 and n_notas == 0,
        passos=Passos(
            loja=bool(config.nome_loja), margem=config.margem_definida, nota=n_notas > 0,
            categorias=(db.scalar(select(func.count(Categoria.id)).where(Categoria.ativa.is_(True))) or 0) > 0,
        ),
        nome_usuario=usuario.nome or usuario.usuario,
        cartoes=Cartoes(
            produtos=n_produtos, notas_novas=len(pendentes), propostas_preco=_propostas(db, pendentes),
            baixo_estoque=n_baixo,
            etiquetas_pendentes=db.scalar(select(func.count()).select_from(Nota).where(Nota.estado == EstadoNota.APLICADA)) or 0,
            manifestacoes_pendentes=manif[0],
            manifestacao_prazo=(manif[1] + PRAZO_MANIFESTACAO).date() if manif[1] else None,
            contas_7_dias=parcelas_7[0], contas_7_dias_valor=int(parcelas_7[1]), contas_atrasadas=atrasadas,
        ),
        ultima_nota=ultima, importada_por=importada_por, outras_pendentes=max(len(pendentes) - 1, 0),
        margem=Margem(
            percentual=config.margem_global, arredondar=config.arredondar_precos, exemplo_custo=Decimal(custo),
            exemplo_calculado=calculado, exemplo_final=arredondar(calculado) if config.arredondar_precos else calculado,
        ),
        atencao_estoque=[
            EstoqueAtencao(id=p.id, nome=p.nome, unidade_venda=p.unidade_venda, estoque_atual=p.estoque_atual, estoque_minimo=p.estoque_minimo)
            for p in atencao
        ],
        atividade=listar_historico(db, por_pagina=6).itens,
    )


# --- X4: sino ---


class Aviso(BaseModel):
    tipo: str  # NOTAS_NOVAS, CIENCIA, MANIFESTACAO, ESTOQUE_BAIXO, CONTA_VENCENDO, CONTA_ATRASADA, ETIQUETAS
    titulo: str
    texto: str
    link: str
    quantidade: int
    em: datetime | None  # quando o aviso surgiu (o mais recente)
    nivel: str  # info | aviso | erro
    lido: bool


class Avisos(BaseModel):
    nao_lidos: int
    itens: list[Aviso]


def calcular_avisos(db: Session, lidos_em: datetime | None, desde: datetime | None) -> list[Aviso]:
    hoje = date.today()
    agora = datetime.now()
    avisos: list[Aviso] = []

    def add(tipo: str, titulo: str, texto: str, link: str, qtd: int, em: datetime | None, nivel: str = "info") -> None:
        if qtd:
            lido = lidos_em is not None and (em is None or em <= lidos_em)
            avisos.append(Aviso(tipo=tipo, titulo=titulo, texto=texto, link=link, quantidade=qtd, em=em, nivel=nivel, lido=lido))

    base_novas = select(func.count(), func.max(Nota.recebida_em)).where(
        Nota.estado.in_(PENDENTES), Nota.descartada_em.is_(None)
    )
    if desde is not None:
        base_novas = base_novas.where(Nota.recebida_em > desde)
    qtd, em = db.execute(base_novas).one()
    add("NOTAS_NOVAS", "Notas novas", f"{qtd} nota(s) nova(s) desde seu último acesso", "/notas?pendentes=true", qtd, em)

    qtd, em = db.execute(
        select(func.count(), func.max(Nota.recebida_em)).where(Nota.estado == EstadoNota.AGUARDANDO_CIENCIA)
    ).one()
    add("CIENCIA", "Aguardando ciência", f"{qtd} nota(s) esperando você dar ciência", "/notas?estado=AGUARDANDO_CIENCIA", qtd, em, "aviso")

    qtd, primeira = db.execute(
        select(func.count(), func.min(func.coalesce(Nota.autorizada_em, Nota.recebida_em))).where(
            Nota.manifestacao == Manifestacao.CIENCIA
        )
    ).one()
    if qtd:
        prazo = primeira + PRAZO_MANIFESTACAO
        add("MANIFESTACAO", "Manifestação pendente", f"{qtd} nota(s); prazo mais próximo em {prazo:%d/%m/%Y}",
            "/notas?manifestacao_pendente=true", qtd, primeira, "erro" if prazo - agora < timedelta(days=10) else "aviso")

    qtd = db.scalar(select(func.count()).select_from(_baixo(_produtos_visiveis(db)).subquery())) or 0
    add("ESTOQUE_BAIXO", "Estoque baixo", f"{qtd} produto(s) com estoque baixo ou zerado", "/produtos/baixo-estoque", qtd,
        datetime.combine(hoje, datetime.min.time()), "aviso")

    qtd, venc = db.execute(
        select(func.count(), func.min(Parcela.vencimento)).where(
            Parcela.situacao == SituacaoParcela.ABERTA, Parcela.vencimento >= hoje, Parcela.vencimento <= hoje + timedelta(days=3)
        )
    ).one()
    add("CONTA_VENCENDO", "Contas vencendo", f"{qtd} conta(s) vencem até {(hoje + timedelta(days=3)):%d/%m}",
        "/financeiro/contas?ver=3dias", qtd, datetime.combine(hoje, datetime.min.time()), "aviso")
    qtd = db.scalar(select(func.count()).select_from(Parcela).where(
        Parcela.situacao == SituacaoParcela.ABERTA, Parcela.vencimento < hoje
    )) or 0
    add("CONTA_ATRASADA", "Contas atrasadas", f"{qtd} conta(s) atrasada(s)", "/financeiro/contas?ver=atrasadas", qtd,
        datetime.combine(hoje, datetime.min.time()), "erro")

    qtd, em = db.execute(
        select(func.count(), func.max(Nota.decidida_em)).where(Nota.estado == EstadoNota.APLICADA)
    ).one()
    add("ETIQUETAS", "Etiquetas pendentes", f"{qtd} nota(s) com etiquetas para atualizar", "/notas?estado=APLICADA", qtd, em)

    # Dúvida 71: nota que o fornecedor cancelou (some quando você rejeita a nota ou depois de 30 dias).
    qtd, em = db.execute(
        select(func.count(), func.max(Nota.cancelada_em)).where(
            Nota.cancelada_em.is_not(None), Nota.cancelada_em >= agora - timedelta(days=30),
            Nota.estado != EstadoNota.REJEITADA, Nota.descartada_em.is_(None),
        )
    ).one()
    add("NOTA_CANCELADA", "Nota cancelada pelo fornecedor",
        f"{qtd} nota(s) cancelada(s) pelo fornecedor. Confira o que fazer com cada uma.", "/notas", qtd, em, "erro")

    sefaz = db.get(EstadoSefaz, 1)
    if sefaz is not None and sefaz.erro_conexao:
        add("ERRO_SEFAZ", "Erro na busca da SEFAZ", sefaz.erro_conexao, "/configuracoes/sefaz", 1, sefaz.ultima_consulta_em, "erro")

    # C6: avisos que a usuária desligou não aparecem no sino.
    config = db.get(Configuracao, 1)
    fora = {t for t in (config.avisos_desligados if config else "").split(",") if t}
    return [a for a in avisos if a.tipo not in fora]


@router.get("/avisos")
def avisos(db: DbSession, usuario: UsuarioAtual) -> Avisos:
    itens = calcular_avisos(db, usuario.avisos_lidos_em, usuario.acesso_anterior)
    return Avisos(nao_lidos=sum(1 for a in itens if not a.lido), itens=itens)


@router.post("/avisos/lidos")
def marcar_lidos(db: DbSession, usuario: UsuarioAtual) -> Avisos:
    # DATETIME do MySQL arredonda os segundos: +1 s garante que o que já existe conta como lido.
    usuario.avisos_lidos_em = datetime.now().replace(microsecond=0) + timedelta(seconds=1)
    db.commit()
    return avisos(db, usuario)

