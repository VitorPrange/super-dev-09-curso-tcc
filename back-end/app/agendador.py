"""Busca automática de notas na SEFAZ, de hora em hora, e manutenção do programa instalado (APScheduler).

Roda dentro do processo do FastAPI. Com mais de um worker (uvicorn --workers N) cada um teria
o seu agendador: rode com um worker só (é o padrão do `fastapi run`)."""

import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler

from app.database import SessionLocal
from app.servicos import atualizacao, backup, sefaz

log = logging.getLogger("pam.sefaz")
_agendador: BackgroundScheduler | None = None


def _tarefa() -> None:
    with SessionLocal() as db:
        # Ciência e manifestações que ainda não chegaram ao governo (sem conexão na hora): tenta de novo.
        try:
            if n := sefaz.enviar_pendentes(db):
                log.info("SEFAZ: %s evento(s) pendente(s) registrado(s)", n)
        except Exception:  # noqa: BLE001 — o agendador não pode morrer por causa disso
            log.exception("Envio dos eventos pendentes falhou")
            db.rollback()
        if sefaz.pode_buscar(db):  # sem certificado ou ainda no bloqueio de 1 hora
            return
        try:
            r = sefaz.buscar(db)
            log.info("Busca na SEFAZ: cStat %s, %s nota(s) nova(s)", r.cstat, r.novas)
        except sefaz.ErroSefaz as e:
            log.warning("Busca na SEFAZ falhou: %s", e)


def _ligado() -> BackgroundScheduler:
    global _agendador
    if _agendador is None:
        _agendador = BackgroundScheduler(timezone="America/Sao_Paulo")
        _agendador.start()
    return _agendador


def iniciar() -> None:
    # 61 min: nunca antes do limite de 1 hora da SEFAZ. max_instances=1: nunca duas buscas juntas.
    _ligado().add_job(
        _tarefa, "interval", minutes=61, id="buscar_sefaz", max_instances=1, coalesce=True, replace_existing=True
    )


def _backup_diario() -> None:
    try:
        if backup.falta_o_de_hoje():
            backup.criar("diario")
    except Exception:  # noqa: BLE001 — a tela Sistema mostra a falha; tenta de novo na próxima volta
        log.exception("Backup diário falhou")


def iniciar_manutencao() -> None:
    """Só no programa instalado: backup do dia e aviso de versão nova.

    O backup é conferido a cada 30 minutos, e não num horário fixo: o computador da loja pode estar desligado ou
    dormindo na hora marcada. misfire_grace_time=None: atrasou, roda assim mesmo."""
    comum = {"max_instances": 1, "coalesce": True, "replace_existing": True, "misfire_grace_time": None}
    tz = ZoneInfo("America/Sao_Paulo")
    _ligado().add_job(
        _backup_diario, "interval", minutes=30, id="backup", next_run_time=datetime.now(tz) + timedelta(minutes=2), **comum
    )
    _ligado().add_job(
        atualizacao.verificar_em_segundo_plano, "interval", hours=6, id="atualizacao",
        next_run_time=datetime.now(tz) + timedelta(seconds=20), **comum,
    )


def parar() -> None:
    global _agendador
    if _agendador is not None:
        _agendador.shutdown(wait=False)
        _agendador = None
