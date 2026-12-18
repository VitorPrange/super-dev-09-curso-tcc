"""Configurações > Sistema: versão, atualização e backup do programa instalado."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError

from app.caminhos import INSTALADO, VERSAO
from app.database import DbSession
from app.seguranca import UsuarioAtual, usuario_atual
from app.servicos import atualizacao, backup, limpeza, mercadorias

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


class Demonstracao(BaseModel):
    tem_planilha: bool


class ResultadoPopular(BaseModel):
    criados: int
    ja_existiam: int
    ignorados: int


@router.get("/demonstracao")
def ver_demonstracao() -> Demonstracao:
    return Demonstracao(tem_planilha=mercadorias.ARQUIVO.exists())


@router.post("/demonstracao")
def popular(db: DbSession, usuario: UsuarioAtual, arquivo: UploadFile | None = None) -> ResultadoPopular:
    """Configurações > Testes > Popular. Com `arquivo`, guarda a planilha para as próximas vezes; sem, usa a guardada."""
    if arquivo is not None:
        conteudo = arquivo.file.read()
    elif mercadorias.ARQUIVO.exists():
        conteudo = mercadorias.ARQUIVO.read_bytes()
    else:
        raise HTTPException(404, "Escolha a planilha de mercadorias primeiro.")
    try:
        if INSTALADO:  # pode ser o computador da loja, com dados de verdade
            backup.criar("antes-de-popular")
        resumo = mercadorias.popular(db, conteudo, usuario)
        db.commit()
    except mercadorias.ErroPlanilha as e:
        raise HTTPException(422, str(e)) from e
    except backup.ErroBackup as e:
        raise HTTPException(503, f"Nada foi alterado, porque o backup falhou. {e}") from e
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(409, "Os produtos mudaram enquanto a planilha entrava. Nada foi gravado; tente de novo.") from e
    if arquivo is not None:  # só depois de dar certo
        mercadorias.ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
        mercadorias.ARQUIVO.write_bytes(conteudo)
    return ResultadoPopular(**vars(resumo))


class ResultadoLimpeza(BaseModel):
    backup: str


@router.post("/limpar")
def limpar(db: DbSession) -> ResultadoLimpeza:
    """Configurações > Testes > Limpar. Apaga tudo, menos as contas. Sem backup, não apaga nada."""
    try:
        copia = backup.criar("antes-de-limpar")
    except backup.ErroBackup as e:
        raise HTTPException(503, f"Nada foi apagado, porque o backup falhou. {e}") from e
    limpeza.limpar(db)
    db.commit()
    limpeza.zerar_numeracao(db)
    return ResultadoLimpeza(backup=copia.name)
