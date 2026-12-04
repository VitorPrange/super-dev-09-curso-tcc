"""Busca automática de notas na SEFAZ, de hora em hora (APScheduler).

Roda dentro do processo do FastAPI. Com mais de um worker (uvicorn --workers N) cada um teria
o seu agendador: rode com um worker só (é o padrão do `fastapi run`)."""

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from app.database import SessionLocal
from app.servicos import sefaz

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


def iniciar() -> None:
    global _agendador
    if _agendador is not None:
        return
    _agendador = BackgroundScheduler(timezone="America/Sao_Paulo")
    # 61 min: nunca antes do limite de 1 hora da SEFAZ. max_instances=1: nunca duas buscas juntas.
    _agendador.add_job(_tarefa, "interval", minutes=61, id="buscar_sefaz", max_instances=1, coalesce=True)
    _agendador.start()


def parar() -> None:
    global _agendador
    if _agendador is not None:
        _agendador.shutdown(wait=False)
        _agendador = None
