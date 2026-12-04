"""C5 (conexão com a SEFAZ), X5 (selo), N1 (ciência) e N10 (manifestação final)."""

from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import func, select

from app.database import DbSession
from app.models import Configuracao, EventoNota, Nota
from app.models.enums import Manifestacao, ModoCiencia, SituacaoEvento, TipoEvento, TipoHistorico
from app.routers.inicio import PRAZO_MANIFESTACAO
from app.seguranca import UsuarioAtual, usuario_atual
from app.servicos import historico, sefaz

router = APIRouter(prefix="/api/sefaz", tags=["sefaz"], dependencies=[Depends(usuario_atual)])

Selo = Literal["CONECTADO", "AGUARDANDO", "SEM_CERTIFICADO", "CERTIFICADO_INVALIDO", "SEM_CONEXAO", "MANUAL"]


class StatusSefaz(BaseModel):
    selo: Selo
    selo_texto: str
    ambiente: Literal["HOMOLOGACAO", "PRODUCAO"]
    certificado: bool
    certificado_titular: str | None
    certificado_cnpj: str | None
    certificado_validade: date | None
    cnpj_loja: str | None
    ultima_consulta_em: datetime | None
    ultimo_resultado: str | None
    ultimos_documentos: int
    proxima_consulta_em: datetime | None
    pode_buscar: bool
    motivo_espera: str | None
    erro_conexao: str | None
    ult_nsu: str
    modo_ciencia: ModoCiencia
    dias_lembrete_manifestacao: int
    eventos_pendentes_envio: int


@router.get("/status")
def status_sefaz(db: DbSession) -> StatusSefaz:
    e = sefaz.estado(db)
    config = db.get(Configuracao, 1)
    assert config is not None
    tem = sefaz.tem_certificado()
    agora = datetime.now()
    proxima = sefaz.proxima_busca(db)
    motivo = sefaz.pode_buscar(db)
    if not tem:
        selo, texto = "SEM_CERTIFICADO", "Modo manual (sem certificado)"
    elif e.certificado_validade and e.certificado_validade < date.today():
        selo, texto = "CERTIFICADO_INVALIDO", "Certificado vencido ou inválido"
    elif e.erro_conexao:
        selo, texto = "SEM_CONEXAO", "Sem conexão com a SEFAZ — tentando de novo"
    elif proxima and proxima > agora:
        minutos = int((proxima - agora).total_seconds() // 60) + 1
        selo, texto = "AGUARDANDO", f"Próxima busca em {minutos} min"
    else:
        selo, texto = "CONECTADO", "XML conectado"
    resultado = None
    if e.ultimo_cstat:
        resultado = (
            "nenhum documento novo" if e.ultimo_cstat == "137"
            else f"{e.ultimos_documentos} documento(s) novo(s)" if e.ultimo_cstat == "138"
            else f"{e.ultimo_cstat} · {e.ultimo_motivo or ''}".strip(" ·")
        )
    pendentes = db.scalar(select(func.count(EventoNota.id)).where(EventoNota.situacao == SituacaoEvento.PENDENTE_ENVIO)) or 0
    return StatusSefaz(
        selo=selo, selo_texto=texto, ambiente="HOMOLOGACAO" if e.ambiente == 2 else "PRODUCAO", certificado=tem,
        certificado_titular=e.certificado_titular, certificado_cnpj=e.certificado_cnpj,
        certificado_validade=e.certificado_validade, cnpj_loja=config.cnpj_loja, ultima_consulta_em=e.ultima_consulta_em,
        ultimo_resultado=resultado, ultimos_documentos=e.ultimos_documentos, proxima_consulta_em=proxima,
        pode_buscar=motivo is None, motivo_espera=motivo, erro_conexao=e.erro_conexao, ult_nsu=e.ult_nsu,
        modo_ciencia=config.modo_ciencia, dias_lembrete_manifestacao=config.dias_lembrete_manifestacao,
        eventos_pendentes_envio=pendentes,
    )


@router.post("/certificado")
async def enviar_certificado(
    db: DbSession, usuario: UsuarioAtual,
    arquivo: Annotated[UploadFile, File()], senha: Annotated[str, Form(max_length=200)] = "",
) -> StatusSefaz:
    """Recebe o .pfx (A1) e a senha. Fica em back-end/secrets/, fora do git e do banco."""
    conteudo = await arquivo.read(200_001)
    if len(conteudo) > 200_000:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Arquivo grande demais para um certificado A1")
    try:
        sefaz.salvar_certificado(db, conteudo, senha, usuario)
    except sefaz.ErroSefaz as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e)) from e
    return status_sefaz(db)


class ResultadoBusca(BaseModel):
    cstat: str
    mensagem: str
    novas: int
    completadas: int
    notas: list[int]


@router.post("/buscar")
def buscar_agora(db: DbSession, usuario: UsuarioAtual) -> ResultadoBusca:
    """Botão "Buscar notas agora". Respeita o limite de 1 busca por hora (429)."""
    if motivo := sefaz.pode_buscar(db):
        codigo = status.HTTP_429_TOO_MANY_REQUESTS if sefaz.tem_certificado() else status.HTTP_409_CONFLICT
        raise HTTPException(codigo, motivo)
    try:
        r = sefaz.buscar(db, usuario)
    except sefaz.ErroSefaz as e:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(e)) from e
    if r.cstat == "137":
        mensagem = "Nenhuma nota nova. A próxima busca fica liberada em 1 hora."
    elif r.cstat == "138":
        mensagem = f"{r.novas} nota(s) nova(s)" + (f" e {r.completadas} com itens recebidos" if r.completadas else "")
    else:
        mensagem = f"A SEFAZ respondeu {r.cstat}: {r.motivo}"
    return ResultadoBusca(cstat=r.cstat, mensagem=mensagem, novas=r.novas, completadas=r.completadas, notas=r.notas)


class ConfigSefaz(BaseModel):
    modo_ciencia: ModoCiencia
    dias_lembrete_manifestacao: Annotated[int, Field(ge=1, le=180)]


@router.put("/config")
def salvar_config(dados: ConfigSefaz, db: DbSession, usuario: UsuarioAtual) -> StatusSefaz:
    config = db.get(Configuracao, 1)
    assert config is not None
    antes = {"modo_ciencia": config.modo_ciencia.value, "dias_lembrete": config.dias_lembrete_manifestacao}
    depois = {"modo_ciencia": dados.modo_ciencia.value, "dias_lembrete": dados.dias_lembrete_manifestacao}
    if antes != depois:
        config.modo_ciencia = dados.modo_ciencia
        config.dias_lembrete_manifestacao = dados.dias_lembrete_manifestacao
        historico.registrar(db, TipoHistorico.CONFIGURACAO, "Configurações da SEFAZ alteradas", usuario,
                            entidade="configuracao", antes=antes, depois=depois)
        db.commit()
    return status_sefaz(db)


# ---------------------------------------------------------------- N1 e N10


class EventoSaida(BaseModel):
    id: int
    tipo: TipoEvento
    justificativa: str | None
    automatico: bool
    situacao: SituacaoEvento
    motivo: str | None
    protocolo: str | None
    criado_em: datetime


def _evento(ev: EventoNota) -> EventoSaida:
    return EventoSaida(id=ev.id, tipo=ev.tipo, justificativa=ev.justificativa, automatico=ev.automatico,
                       situacao=ev.situacao, motivo=ev.motivo, protocolo=ev.protocolo, criado_em=ev.criado_em)


def _nota(db, nota_id: int) -> Nota:
    nota = db.get(Nota, nota_id)
    if nota is None or nota.descartada_em is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nota não encontrada")
    return nota


class Reenvio(BaseModel):
    registrados: int
    pendentes: int


@router.post("/eventos/enviar")
def enviar_pendentes(db: DbSession) -> Reenvio:
    """Botão "Enviar agora": manda de novo a ciência e as manifestações que ainda não chegaram ao governo."""
    if not sefaz.tem_certificado():
        raise HTTPException(status.HTTP_409_CONFLICT, "Envie o certificado digital antes")
    registrados = sefaz.enviar_pendentes(db)
    pendentes = db.scalar(select(func.count(EventoNota.id)).where(EventoNota.situacao == SituacaoEvento.PENDENTE_ENVIO)) or 0
    return Reenvio(registrados=registrados, pendentes=pendentes)


@router.get("/notas/{nota_id}/eventos")
def eventos(nota_id: int, db: DbSession) -> list[EventoSaida]:
    _nota(db, nota_id)
    return [_evento(ev) for ev in db.scalars(select(EventoNota).where(EventoNota.nota_id == nota_id).order_by(EventoNota.id))]


@router.post("/notas/{nota_id}/ciencia")
def dar_ciencia(nota_id: int, db: DbSession, usuario: UsuarioAtual) -> EventoSaida:
    """N1: ciência manual. Depois dela a SEFAZ libera o XML completo na próxima busca."""
    nota = _nota(db, nota_id)
    if nota.manifestacao is not Manifestacao.SEM:
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta nota já tem ciência ou manifestação")
    try:
        ev = sefaz.registrar_evento(db, nota, TipoEvento.CIENCIA, None, usuario)
    except sefaz.ErroSefaz as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e)) from e
    db.commit()
    return _evento(ev)


Justificativa = Annotated[str, StringConstraints(strip_whitespace=True, min_length=15, max_length=255)]


class Manifestar(BaseModel):
    tipo: Literal["CONFIRMACAO", "DESCONHECIMENTO", "NAO_REALIZADA"]
    justificativa: Justificativa | None = None


@router.post("/notas/{nota_id}/manifestacao")
def manifestar(nota_id: int, dados: Manifestar, db: DbSession, usuario: UsuarioAtual) -> EventoSaida:
    """N10: manifestação final. "Operação não realizada" exige justificativa (15 a 255 caracteres)."""
    nota = _nota(db, nota_id)
    if nota.manifestacao not in (Manifestacao.SEM, Manifestacao.CIENCIA):
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta nota já tem manifestação final")
    tipo = TipoEvento[dados.tipo]
    if tipo is TipoEvento.NAO_REALIZADA and not dados.justificativa:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Escreva a justificativa (mínimo de 15 caracteres)")
    try:
        ev = sefaz.registrar_evento(db, nota, tipo, dados.justificativa if tipo is TipoEvento.NAO_REALIZADA else None, usuario)
    except sefaz.ErroSefaz as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e)) from e
    db.commit()
    return _evento(ev)


class Pendente(BaseModel):
    nota_id: int
    numero: str | None
    fornecedor: str | None
    valor_total: int | None
    autorizada_em: datetime | None
    ciencia_em: datetime | None
    prazo: date | None
    dias_restantes: int | None


@router.get("/manifestacoes/pendentes")
def pendentes(db: DbSession) -> list[Pendente]:
    """Notas com ciência e sem manifestação final, prazo mais próximo primeiro."""
    hoje = date.today()
    saida = []
    notas = db.scalars(select(Nota).where(Nota.manifestacao == Manifestacao.CIENCIA, Nota.descartada_em.is_(None)))
    for n in notas:
        base = n.autorizada_em or n.emitida_em or n.ciencia_em
        prazo = (base + PRAZO_MANIFESTACAO).date() if base else None
        saida.append(Pendente(
            nota_id=n.id, numero=n.numero,
            fornecedor=(n.fornecedor.apelido or n.fornecedor.nome) if n.fornecedor else n.emitente_nome,
            valor_total=n.valor_total, autorizada_em=n.autorizada_em, ciencia_em=n.ciencia_em, prazo=prazo,
            dias_restantes=(prazo - hoje).days if prazo else None,
        ))
    return sorted(saida, key=lambda p: (p.prazo is None, p.prazo or hoje))

