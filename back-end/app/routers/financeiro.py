"""F1 (contas a pagar), F2 (pagamento), F3 (fluxo de caixa) e F4 (lançamentos).

Nada é editado nem apagado: pagamento reaberto e lançamento errado se corrigem com estorno."""

from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.database import DbSession
from app.models import Fornecedor, Lancamento, Nota, Parcela
from app.models.enums import FormaPagamento, OrigemLancamento, SituacaoParcela, TipoHistorico, TipoLancamento
from app.schemas.comum import Pagina
from app.seguranca import UsuarioAtual, usuario_atual
from app.servicos import financeiro, historico

router = APIRouter(prefix="/api/financeiro", tags=["financeiro"], dependencies=[Depends(usuario_atual)])

Texto = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Descricao = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
NomeCategoria = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
Valor = Annotated[int, Field(gt=0, le=2_000_000_000)]

# Situação mostrada na tela (ATRASADA e VENCE_HOJE são calculadas a partir de ABERTA).
SituacaoConta = Literal["ABERTA", "VENCE_HOJE", "ATRASADA", "PAGA"]
FiltroSituacao = Literal["ABERTAS", "ATRASADAS", "PAGAS", "TODAS"]


# ---------------------------------------------------------------- F1 / F2


class ContaSaida(BaseModel):
    id: int
    vencimento: date
    valor: int
    descricao: str | None
    numero: str | None
    fornecedor_id: int | None
    fornecedor_nome: str | None
    nota_id: int | None
    nota_numero: str | None
    parcela_de: str | None  # "1/3"
    manual: bool
    situacao: SituacaoConta
    dias_atraso: int
    paga_em: date | None
    valor_pago: int | None  # numa conta em aberto: o que já foi pago em partes
    falta: int  # quanto ainda falta pagar (0 se paga)
    forma_pagamento: str | None
    observacao: str | None


def falta_pagar(p: Parcela) -> int:
    """O que ainda falta da conta: o valor menos o que já foi pago em partes."""
    if p.situacao is SituacaoParcela.PAGA:
        return 0
    return max(p.valor - (p.valor_pago or 0), 0)


class ResumoValor(BaseModel):
    valor: int
    quantidade: int


class ResumoContas(BaseModel):
    a_vencer_7_dias: ResumoValor
    vencem_hoje: ResumoValor
    atrasadas: ResumoValor
    pagas_no_mes: ResumoValor


def nome_fornecedor(f: Fornecedor | None) -> str | None:
    return (f.apelido or f.nome) if f else None


def _situacao(p: Parcela, hoje: date) -> tuple[SituacaoConta, int]:
    if p.situacao is SituacaoParcela.PAGA:
        return "PAGA", 0
    if p.vencimento < hoje:
        return "ATRASADA", (hoje - p.vencimento).days
    if p.vencimento == hoje:
        return "VENCE_HOJE", 0
    return "ABERTA", 0


def _ordem_na_nota(db: Session, parcelas: list[Parcela]) -> dict[int, str]:
    """"1/3": posição da parcela entre as da mesma nota, por vencimento."""
    notas = {p.nota_id for p in parcelas if p.nota_id}
    if not notas:
        return {}
    todas = db.execute(
        select(Parcela.id, Parcela.nota_id)
        .where(Parcela.nota_id.in_(notas), Parcela.situacao != SituacaoParcela.CANCELADA)
        .order_by(Parcela.nota_id, Parcela.vencimento, Parcela.id)
    ).all()
    por_nota: dict[int, list[int]] = {}
    for pid, nid in todas:
        por_nota.setdefault(nid, []).append(pid)
    return {pid: f"{i + 1}/{len(ids)}" for ids in por_nota.values() for i, pid in enumerate(ids)}


def contas_saida(db: Session, parcelas: list[Parcela]) -> list[ContaSaida]:
    hoje = date.today()
    ordem = _ordem_na_nota(db, parcelas)
    saida = []
    for p in parcelas:
        situacao, atraso = _situacao(p, hoje)
        fornecedor = p.fornecedor or (p.nota.fornecedor if p.nota else None)
        saida.append(ContaSaida(
            id=p.id, vencimento=p.vencimento, valor=p.valor, descricao=p.descricao, numero=p.numero,
            fornecedor_id=fornecedor.id if fornecedor else None,
            fornecedor_nome=nome_fornecedor(fornecedor) or (p.nota.emitente_nome if p.nota else None),
            nota_id=p.nota_id, nota_numero=p.nota.numero if p.nota else None, parcela_de=ordem.get(p.id),
            manual=p.nota_id is None, situacao=situacao, dias_atraso=atraso, paga_em=p.paga_em,
            valor_pago=p.valor_pago, falta=falta_pagar(p), forma_pagamento=p.forma_pagamento,
            observacao=p.observacao,
        ))
    return saida


VISIVEIS = (SituacaoParcela.ABERTA, SituacaoParcela.PAGA)  # PREVISTA (nota não aplicada) e CANCELADA não são contas


def _fornecedor_da_parcela():
    """fornecedor_id da conta manual, ou o da nota."""
    return func.coalesce(Parcela.fornecedor_id, Nota.fornecedor_id)


@router.get("/contas")
def contas(
    db: DbSession,
    situacao: FiltroSituacao = "ABERTAS",
    fornecedor_id: int | None = None,
    origem: Literal["NOTA", "MANUAL"] | None = None,
    de: date | None = None,
    ate: date | None = None,
    q: str | None = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=100)] = 50,
) -> Pagina[ContaSaida]:
    hoje = date.today()
    filtros = [Parcela.situacao.in_(VISIVEIS)]
    if situacao == "ABERTAS":
        filtros.append(Parcela.situacao == SituacaoParcela.ABERTA)
    elif situacao == "ATRASADAS":
        filtros += [Parcela.situacao == SituacaoParcela.ABERTA, Parcela.vencimento < hoje]
    elif situacao == "PAGAS":
        filtros.append(Parcela.situacao == SituacaoParcela.PAGA)
    if fornecedor_id is not None:
        filtros.append(_fornecedor_da_parcela() == fornecedor_id)
    if origem == "NOTA":
        filtros.append(Parcela.nota_id.is_not(None))
    elif origem == "MANUAL":
        filtros.append(Parcela.nota_id.is_(None))
    if de:
        filtros.append(Parcela.vencimento >= de)
    if ate:
        filtros.append(Parcela.vencimento <= ate)
    if q and q.strip():
        termo = q.strip()
        f2 = aliased(Fornecedor)
        filtros.append(or_(
            Parcela.descricao.contains(termo, autoescape=True), Nota.numero.contains(termo, autoescape=True),
            Nota.emitente_nome.contains(termo, autoescape=True), f2.apelido.contains(termo, autoescape=True),
            f2.nome.contains(termo, autoescape=True),
        ))
        base = (select(Parcela).outerjoin(Nota, Nota.id == Parcela.nota_id)
                .outerjoin(f2, f2.id == _fornecedor_da_parcela()).where(*filtros))
    else:
        base = select(Parcela).outerjoin(Nota, Nota.id == Parcela.nota_id).where(*filtros)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    # Abertas: vencimento mais próximo primeiro. Pagas: as mais recentes primeiro.
    ordem = (Parcela.paga_em.desc(), Parcela.id.desc()) if situacao == "PAGAS" else (Parcela.vencimento, Parcela.id)
    parcelas = list(db.scalars(base.order_by(*ordem).offset((pagina - 1) * por_pagina).limit(por_pagina)))
    return Pagina(itens=contas_saida(db, parcelas), total=total, pagina=pagina, por_pagina=por_pagina)


@router.get("/contas/resumo")
def resumo_contas(db: DbSession) -> ResumoContas:
    hoje = date.today()
    inicio_mes = hoje.replace(day=1)

    def soma(*filtros, coluna=Parcela.valor) -> ResumoValor:
        valor, qtd = db.execute(select(func.coalesce(func.sum(coluna), 0), func.count()).where(*filtros)).one()
        return ResumoValor(valor=int(valor), quantidade=qtd)

    aberta = Parcela.situacao == SituacaoParcela.ABERTA
    falta = Parcela.valor - func.coalesce(Parcela.valor_pago, 0)  # conta paga em partes: só o que falta
    return ResumoContas(
        a_vencer_7_dias=soma(aberta, Parcela.vencimento > hoje, Parcela.vencimento <= hoje + timedelta(days=7),
                             coluna=falta),
        vencem_hoje=soma(aberta, Parcela.vencimento == hoje, coluna=falta),
        atrasadas=soma(aberta, Parcela.vencimento < hoje, coluna=falta),
        pagas_no_mes=soma(Parcela.situacao == SituacaoParcela.PAGA, Parcela.paga_em >= inicio_mes,
                          coluna=Parcela.valor_pago),
    )


class NovaConta(BaseModel):
    descricao: Descricao
    vencimento: date
    valor: Valor
    fornecedor_id: int | None = None
    numero: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    observacao: Texto | None = None


def _parcela(db: Session, conta_id: int) -> Parcela:
    p = db.get(Parcela, conta_id)
    if p is None or p.situacao not in VISIVEIS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conta não encontrada")
    return p


@router.post("/contas", status_code=status.HTTP_201_CREATED)
def nova_conta(dados: NovaConta, db: DbSession, usuario: UsuarioAtual) -> ContaSaida:
    """Conta lançada à mão (luz, aluguel, boleto sem nota). Nasce ABERTA."""
    if dados.fornecedor_id is not None and db.get(Fornecedor, dados.fornecedor_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Fornecedor não encontrado")
    p = Parcela(
        descricao=dados.descricao, vencimento=dados.vencimento, valor=dados.valor, fornecedor_id=dados.fornecedor_id,
        numero=dados.numero or None, observacao=dados.observacao or None, situacao=SituacaoParcela.ABERTA,
    )
    db.add(p)
    db.flush()
    historico.registrar(
        db, TipoHistorico.LANCAMENTO, f"Conta a pagar criada: {dados.descricao}", usuario,
        entidade="parcela", entidade_id=p.id, depois={"valor": dados.valor, "vencimento": dados.vencimento.isoformat()},
    )
    db.commit()
    return contas_saida(db, [p])[0]


class Pagamento(BaseModel):
    data: date | None = None  # hoje se vazio
    valor_pago: Valor | None = None  # o que falta da conta se vazio
    forma_pagamento: FormaPagamento
    observacao: Texto | None = None
    # False = pagamento de uma parte: a conta continua em aberto com o resto (dúvida 52).
    # True = este pagamento fecha a conta, mesmo com valor diferente (desconto ou juros).
    quitar: bool = True


def _descricao_conta(p: Parcela) -> str:
    if p.nota:
        quem = nome_fornecedor(p.nota.fornecedor) or p.nota.emitente_nome or ""
        return f"Pagamento NF {p.nota.numero or '?'}{' · ' + quem if quem else ''}"
    return f"Pagamento: {p.descricao or 'conta'}"


@router.post("/contas/{conta_id}/pagar")
def pagar(conta_id: int, dados: Pagamento, db: DbSession, usuario: UsuarioAtual) -> ContaSaida:
    """F2: gera uma despesa (origem PAGAMENTO) no fluxo de caixa e, se `quitar`, a parcela vira PAGA.

    Pagamento de uma parte (`quitar=false`): a conta segue em aberto e `valor_pago` soma o que já foi pago."""
    p = _parcela(db, conta_id)
    if p.situacao is SituacaoParcela.PAGA:
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta conta já está paga")
    data = dados.data or date.today()
    if data > date.today():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "A data do pagamento não pode ser no futuro")
    falta = falta_pagar(p)
    valor = dados.valor_pago or falta
    parte = not dados.quitar
    if parte and valor >= falta:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Para pagar só uma parte, o valor tem que ser menor do que falta. Para pagar tudo, marque que quita a conta.",
        )
    p.valor_pago = (p.valor_pago or 0) + valor
    p.forma_pagamento = dados.forma_pagamento.value
    if not parte:
        p.situacao = SituacaoParcela.PAGA
        p.paga_em = data
    if dados.observacao:
        p.observacao = dados.observacao
    categoria = "Fornecedores" if (p.nota_id or p.fornecedor_id) else "Outros"
    descricao = _descricao_conta(p) + (" (parte)" if parte else "")
    financeiro.lancar(
        db, TipoLancamento.DESPESA, valor, descricao, categoria, OrigemLancamento.PAGAMENTO, usuario,
        data=data, forma=dados.forma_pagamento, parcela_id=p.id, observacao=dados.observacao or None,
    )
    historico.registrar(
        db, TipoHistorico.PAGAMENTO, descricao, usuario, entidade="parcela", entidade_id=p.id,
        depois={"valor_pago": valor, "data": data.isoformat(), "forma": dados.forma_pagamento.value,
                "parte": parte, "falta": falta_pagar(p)},
    )
    db.commit()
    return contas_saida(db, [p])[0]


class Motivo(BaseModel):
    motivo: Texto | None = None


@router.post("/contas/{conta_id}/reabrir")
def reabrir(conta_id: int, dados: Motivo, db: DbSession, usuario: UsuarioAtual) -> ContaSaida:
    """Desfaz os pagamentos (o inteiro e as partes): a conta volta a ABERTA, sem nada pago,
    e cada despesa ganha um estorno (receita)."""
    p = _parcela(db, conta_id)
    if p.situacao is not SituacaoParcela.PAGA and not p.valor_pago:
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta conta não tem pagamento para desfazer")
    estornados = select(Lancamento.estorno_de_id).where(Lancamento.estorno_de_id.is_not(None))
    for lanc in db.scalars(
        select(Lancamento).where(
            Lancamento.parcela_id == p.id, Lancamento.origem == OrigemLancamento.PAGAMENTO,
            Lancamento.id.not_in(estornados),
        ).order_by(Lancamento.id)
    ):
        financeiro.estornar(db, lanc, dados.motivo or "Pagamento reaberto", usuario)
    antes = {"valor_pago": p.valor_pago, "data": p.paga_em.isoformat() if p.paga_em else None}
    p.situacao = SituacaoParcela.ABERTA
    p.paga_em = None
    p.valor_pago = None
    p.forma_pagamento = None
    historico.registrar(
        db, TipoHistorico.PAGAMENTO, f"Pagamento reaberto: {_descricao_conta(p).removeprefix('Pagamento ')}", usuario,
        entidade="parcela", entidade_id=p.id, antes=antes, depois={"motivo": dados.motivo},
    )
    db.commit()
    return contas_saida(db, [p])[0]


# ---------------------------------------------------------------- F4


class LancamentoSaida(BaseModel):
    id: int
    tipo: TipoLancamento
    valor: int
    data: date
    descricao: str
    categoria: str
    forma_pagamento: FormaPagamento | None
    origem: OrigemLancamento
    venda_id: int | None
    parcela_id: int | None
    estorno_de_id: int | None
    estornado: bool  # já tem um estorno
    travado: bool  # automático: só se desfaz pela origem (venda ou conta)
    observacao: str | None


def _lancamentos_saida(db: Session, lancs: list[Lancamento]) -> list[LancamentoSaida]:
    ids = [lanc.id for lanc in lancs]
    estornados = set(db.scalars(select(Lancamento.estorno_de_id).where(Lancamento.estorno_de_id.in_(ids)))) if ids else set()
    return [
        LancamentoSaida(
            id=lanc.id, tipo=lanc.tipo, valor=lanc.valor, data=lanc.data, descricao=lanc.descricao,
            categoria=lanc.categoria, forma_pagamento=lanc.forma_pagamento, origem=lanc.origem,
            venda_id=lanc.venda_id, parcela_id=lanc.parcela_id, estorno_de_id=lanc.estorno_de_id,
            estornado=lanc.id in estornados, travado=lanc.origem is not OrigemLancamento.MANUAL,
            observacao=lanc.observacao,
        )
        for lanc in lancs
    ]


@router.get("/lancamentos")
def lancamentos(
    db: DbSession,
    tipo: TipoLancamento | None = None,
    origem: Annotated[list[OrigemLancamento] | None, Query()] = None,
    de: date | None = None,
    ate: date | None = None,
    q: str | None = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=100)] = 50,
) -> Pagina[LancamentoSaida]:
    filtros = []
    if tipo:
        filtros.append(Lancamento.tipo == tipo)
    if origem:
        filtros.append(Lancamento.origem.in_(origem))
    if de:
        filtros.append(Lancamento.data >= de)
    if ate:
        filtros.append(Lancamento.data <= ate)
    if q and q.strip():
        termo = q.strip()
        filtros.append(or_(Lancamento.descricao.contains(termo, autoescape=True),
                           Lancamento.categoria.contains(termo, autoescape=True)))
    total = db.scalar(select(func.count(Lancamento.id)).where(*filtros)) or 0
    lancs = list(db.scalars(
        select(Lancamento).where(*filtros).order_by(Lancamento.data.desc(), Lancamento.id.desc())
        .offset((pagina - 1) * por_pagina).limit(por_pagina)
    ))
    return Pagina(itens=_lancamentos_saida(db, lancs), total=total, pagina=pagina, por_pagina=por_pagina)


@router.get("/categorias")
def categorias(db: DbSession) -> list[str]:
    """Categorias financeiras: as padrão mais as já usadas (texto livre, D-F4)."""
    usadas = db.scalars(select(Lancamento.categoria).distinct())
    vistas = list(financeiro.CATEGORIAS_PADRAO)
    for c in usadas:
        if c not in vistas:
            vistas.append(c)
    return vistas


class NovoLancamento(BaseModel):
    tipo: TipoLancamento
    descricao: Descricao
    valor: Valor
    data: date | None = None
    categoria: NomeCategoria
    forma_pagamento: FormaPagamento | None = None
    observacao: Texto | None = None


@router.post("/lancamentos", status_code=status.HTTP_201_CREATED)
def novo_lancamento(dados: NovoLancamento, db: DbSession, usuario: UsuarioAtual) -> LancamentoSaida:
    lanc = financeiro.lancar(
        db, dados.tipo, dados.valor, dados.descricao, dados.categoria, OrigemLancamento.MANUAL, usuario,
        data=dados.data, forma=dados.forma_pagamento, observacao=dados.observacao or None,
    )
    sinal = "+" if dados.tipo is TipoLancamento.RECEITA else "−"
    historico.registrar(
        db, TipoHistorico.LANCAMENTO, f"Lançamento manual: {dados.descricao} ({sinal})", usuario,
        entidade="lancamento", entidade_id=lanc.id,
        depois={"tipo": dados.tipo.value, "valor": dados.valor, "categoria": dados.categoria},
    )
    db.commit()
    return _lancamentos_saida(db, [lanc])[0]


@router.post("/lancamentos/{lancamento_id}/estornar")
def estornar_lancamento(lancamento_id: int, dados: Motivo, db: DbSession, usuario: UsuarioAtual) -> LancamentoSaida:
    """Só lançamento manual. Venda se estorna na venda rápida; pagamento se reabre na conta."""
    lanc = db.get(Lancamento, lancamento_id)
    if lanc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lançamento não encontrado")
    if lanc.origem is OrigemLancamento.VENDA:
        raise HTTPException(status.HTTP_409_CONFLICT, "Lançamento de venda: estorne pela venda rápida")
    if lanc.origem is OrigemLancamento.PAGAMENTO:
        raise HTTPException(status.HTTP_409_CONFLICT, "Lançamento de pagamento: reabra a conta em Contas a pagar")
    inverso = financeiro.estornar(db, lanc, dados.motivo or "", usuario)
    historico.registrar(
        db, TipoHistorico.LANCAMENTO, f"Lançamento estornado: {lanc.descricao}", usuario,
        entidade="lancamento", entidade_id=lanc.id, depois={"estorno_id": inverso.id, "motivo": dados.motivo},
    )
    db.commit()
    return _lancamentos_saida(db, [inverso])[0]


# ---------------------------------------------------------------- F3


class DiaFluxo(BaseModel):
    dia: date
    entradas: int
    saidas: int
    saidas_previstas: int


class LinhaFluxo(BaseModel):
    data: date
    descricao: str
    categoria: str
    origem: OrigemLancamento | Literal["PREVISTO"]
    entrada: int
    saida: int
    saldo: int
    lancamento_id: int | None
    parcela_id: int | None
    venda_id: int | None


class Fluxo(BaseModel):
    de: date
    ate: date
    saldo_inicial: int  # tudo que entrou − saiu antes de "de"
    entradas: int
    saidas: int
    saldo_periodo: int
    previsto_saidas: int  # contas abertas que vencem no período (atrasadas entram no primeiro dia)
    saldo_previsto: int  # saldo final − contas abertas
    dias: list[DiaFluxo]
    movimentos: list[LinhaFluxo]  # mais recente primeiro


def _sinal():
    return case((Lancamento.tipo == TipoLancamento.RECEITA, Lancamento.valor), else_=-Lancamento.valor)


@router.get("/fluxo")
def fluxo(
    db: DbSession,
    de: date | None = None,
    ate: date | None = None,
    previsto: bool = True,
    origem: Annotated[list[OrigemLancamento] | None, Query()] = None,
    grupo: Literal["VENDAS", "CONTAS"] | None = None,
) -> Fluxo:
    """Calculado em Python a partir de `lancamento` e `parcela` (sem view no MySQL: o volume é pequeno)."""
    hoje = date.today()
    de = de or hoje.replace(day=1)
    if ate is None:
        proximo = (de.replace(day=28) + timedelta(days=4)).replace(day=1)
        ate = proximo - timedelta(days=1)
    if ate < de:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "O fim do período vem antes do início")
    if (ate - de).days > 366:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Período de no máximo um ano")

    filtro_origem = [Lancamento.origem.in_(origem)] if origem else []
    # Filtro "De onde veio" da tela (dúvida 60): vendas ou contas pagas, cada um com os próprios estornos.
    if grupo == "VENDAS":
        filtro_origem.append(Lancamento.venda_id.is_not(None))
    elif grupo == "CONTAS":
        filtro_origem.append(Lancamento.parcela_id.is_not(None))
    saldo_inicial = int(db.scalar(
        select(func.coalesce(func.sum(_sinal()), 0)).where(Lancamento.data < de, *filtro_origem)
    ) or 0)
    lancs = list(db.scalars(
        select(Lancamento).where(Lancamento.data >= de, Lancamento.data <= ate, *filtro_origem)
        .order_by(Lancamento.data, Lancamento.id)
    ))
    previstas: list[Parcela] = []
    if previsto and ate >= hoje and grupo != "VENDAS":
        previstas = list(db.scalars(
            select(Parcela).where(Parcela.situacao == SituacaoParcela.ABERTA, Parcela.vencimento <= ate)
            .order_by(Parcela.vencimento, Parcela.id)
        ))

    dias: dict[date, DiaFluxo] = {}
    d = de
    while d <= ate:
        dias[d] = DiaFluxo(dia=d, entradas=0, saidas=0, saidas_previstas=0)
        d += timedelta(days=1)

    linhas: list[LinhaFluxo] = []
    saldo = saldo_inicial
    entradas = saidas = 0
    for lanc in lancs:
        entrada = lanc.valor if lanc.tipo is TipoLancamento.RECEITA else 0
        saida = lanc.valor if lanc.tipo is TipoLancamento.DESPESA else 0
        entradas += entrada
        saidas += saida
        saldo += entrada - saida
        dias[lanc.data].entradas += entrada
        dias[lanc.data].saidas += saida
        linhas.append(LinhaFluxo(
            data=lanc.data, descricao=lanc.descricao, categoria=lanc.categoria, origem=lanc.origem,
            entrada=entrada, saida=saida, saldo=saldo, lancamento_id=lanc.id, parcela_id=lanc.parcela_id,
            venda_id=lanc.venda_id,
        ))
    saldo_final = saldo
    previsto_total = 0
    contas = {c.id: c for c in contas_saida(db, previstas)}
    for p in previstas:
        dia = max(p.vencimento, hoje, de)  # atrasada conta como "a pagar hoje"
        resto = falta_pagar(p)  # paga em partes: só o que falta
        previsto_total += resto
        saldo -= resto
        dias[dia].saidas_previstas += resto
        c = contas[p.id]
        quem = c.fornecedor_nome or ""
        texto = f"NF {c.nota_numero}{' · ' + c.parcela_de if c.parcela_de else ''}" if c.nota_id else (c.descricao or "Conta")
        linhas.append(LinhaFluxo(
            data=p.vencimento, descricao=f"Previsto: {texto}{' · ' + quem if quem and c.nota_id else ''}",
            categoria="Fornecedores" if c.fornecedor_id or c.nota_id else "Outros", origem="PREVISTO",
            entrada=0, saida=resto, saldo=saldo, lancamento_id=None, parcela_id=p.id, venda_id=None,
        ))
    linhas.reverse()
    return Fluxo(
        de=de, ate=ate, saldo_inicial=saldo_inicial, entradas=entradas, saidas=saidas,
        saldo_periodo=entradas - saidas, previsto_saidas=previsto_total, saldo_previsto=saldo_final - previsto_total,
        dias=list(dias.values()), movimentos=linhas,
    )

