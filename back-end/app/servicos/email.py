"""Envio de e-mail (smtplib da biblioteca padrão).

Com SMTP_HOST no .env, manda de verdade. Sem ele (desenvolvimento e testes), grava o e-mail como arquivo
.eml em back-end/emails/ e escreve no log onde ficou: dá para abrir no Outlook/Thunderbird ou no bloco de notas.
"""

import logging
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage

from app.caminhos import PASTA_DADOS
from app.config import get_settings

log = logging.getLogger(__name__)
PASTA_SAIDA = PASTA_DADOS / "emails"


def enviar(para: str, assunto: str, texto: str) -> None:
    cfg = get_settings()
    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = cfg.smtp_remetente or cfg.smtp_usuario or "PAM Agro <nao-responda@pam-agro.local>"
    msg["To"] = para
    msg.set_content(texto)

    if not cfg.smtp_host:
        PASTA_SAIDA.mkdir(exist_ok=True)
        arquivo = PASTA_SAIDA / f"{datetime.now():%Y%m%d-%H%M%S-%f}.eml"
        arquivo.write_bytes(bytes(msg))
        log.warning("SMTP_HOST vazio: e-mail para %s gravado em %s", para, arquivo)
        return

    contexto = ssl.create_default_context()
    if cfg.smtp_ssl:
        with smtplib.SMTP_SSL(cfg.smtp_host, cfg.smtp_porta, context=contexto, timeout=20) as smtp:
            _entrar_e_mandar(smtp, msg)
    else:
        with smtplib.SMTP(cfg.smtp_host, cfg.smtp_porta, timeout=20) as smtp:
            smtp.starttls(context=contexto)
            _entrar_e_mandar(smtp, msg)


def _entrar_e_mandar(smtp: smtplib.SMTP, msg: EmailMessage) -> None:
    cfg = get_settings()
    if cfg.smtp_usuario:
        smtp.login(cfg.smtp_usuario, cfg.smtp_senha)
    smtp.send_message(msg)
