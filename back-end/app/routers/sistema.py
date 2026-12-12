"""Configurações > Sistema: versão, atualização e backup do programa instalado."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.caminhos import INSTALADO, VERSAO
from app.seguranca import usuario_atual
from app.servicos import atualizacao, backup

router = APIRouter(prefix="/api/sistema", tags=["sistema"], dependencies=[Depends(usuario_atual)])


class ResultadoAtualizacao(BaseModel):
    ok: bool
    versao: str
    mensagem: str


class Atualizacao(BaseModel):
    nova_versao: str | None
    novidades: str | None
    tamanho: int | None
    verificado_em: datetime | None
    fase: atualizacao.Fase
    progresso: int
    erro: str | None
    ultimo_resultado: ResultadoAtualizacao | None


class Backups(BaseModel):
    pasta: str
    quantidade: int
    ultimo_em: datetime | None
    erro: str | None


class Sistema(BaseModel):
    instalado: bool
    versao: str
    atualizacao: Atualizacao
    backup: Backups


@router.get("")
def ver() -> Sistema:
    e = atualizacao.estado
    nova = e.disponivel
    resultado = atualizacao.ultimo_resultado()
    arquivos = backup.listar()
    return Sistema(
        instalado=INSTALADO,
        versao=VERSAO,
        atualizacao=Atualizacao(
            nova_versao=nova.numero if nova else None,
            novidades=nova.novidades if nova else None,
            tamanho=nova.tamanho if nova else None,
            verificado_em=e.verificado_em,
            fase=e.fase,
            progresso=e.progresso,
            erro=e.erro,
            ultimo_resultado=ResultadoAtualizacao(**resultado) if resultado else None,
        ),
        backup=Backups(
            pasta=str(backup.PASTA),
            quantidade=len(arquivos),
            ultimo_em=datetime.fromtimestamp(arquivos[0].stat().st_mtime) if arquivos else None,
            erro=backup.ultimo_erro,
        ),
    )


@router.post("/verificar")
def verificar() -> Sistema:
    try:
        atualizacao.verificar()
    except atualizacao.ErroAtualizacao as e:
        raise HTTPException(503, str(e)) from e
    return ver()


@router.post("/atualizar", status_code=202)
def atualizar() -> Sistema:
    try:
        atualizacao.iniciar()
    except atualizacao.ErroAtualizacao as e:
        raise HTTPException(409, str(e)) from e
    return ver()


@router.post("/backup")
def fazer_backup() -> Sistema:
    try:
        backup.criar("manual")
    except backup.ErroBackup as e:
        raise HTTPException(503, str(e)) from e
    return ver()
