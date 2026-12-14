"""PAMAgro.exe: liga o Pet Agro (se ainda não estiver ligado) e abre a tela no navegador.

    PAMAgro.exe                     ícone da área de trabalho
    PAMAgro.exe --segundo-plano     ao entrar no Windows: liga sem abrir o navegador
"""

import logging
import sys
import threading
import time
import webbrowser

from instalado import banco, comum
from instalado.comum import ErroPam, Trava, configurar_log, gravar, ler_porta, mensagem, pam_no_ar, reservar_porta

log = logging.getLogger("pam.servidor")
ESPERA_OUTRO = 600  # uma atualização em andamento pode levar alguns minutos
ESPERA_BANCO = 180  # ao ligar o computador, o banco sobe junto


def abrir_tela() -> None:
    webbrowser.open(f"http://127.0.0.1:{ler_porta()}/")


def _conferir_banco() -> None:
    if not banco.ENV.exists():
        raise ErroPam("Falta a configuração do Pet Agro.")
    from sqlalchemy.engine import make_url

    from app.config import get_settings

    get_settings.cache_clear()
    url = make_url(get_settings().database_url)
    banco.esperar_banco(url.port or comum.PORTA_BANCO, ESPERA_BANCO)
    try:
        banco.conectar(url.username or "", url.password or "", url.port or comum.PORTA_BANCO).close()
    except Exception as e:
        raise ErroPam("O Pet Agro não conseguiu entrar no banco de dados.") from e


def _consertar() -> None:
    """Roda o preparo como administrador: religa o banco, recria a configuração que faltar."""
    from app.servicos.atualizacao import ErroAtualizacao, executar_como_administrador

    try:
        codigo = executar_como_administrador(comum.PASTA_EXE / "PAMAgro-Suporte.exe", "preparar")
    except ErroAtualizacao as e:
        raise ErroPam(str(e)) from e
    if codigo:
        raise ErroPam("Não deu para consertar sozinho. Reinicie o computador; se continuar, chame o suporte.")


def ligar(trava: Trava, mostrar: bool) -> None:
    """Vira o servidor e só volta quando ele desliga."""
    try:
        _conferir_banco()
    except ErroPam as e:
        log.error("%s", e)
        trava.soltar()  # o conserto precisa dela
        if not mensagem(f"{e}\n\nQuer que o Pet Agro tente consertar agora? O Windows vai pedir permissão.", pergunta=True):
            raise ErroPam("O Pet Agro não foi aberto. Abra pelo ícone para tentar de novo.") from e
        _consertar()
        if not trava.esperar(60):
            return  # outro Pet Agro já ligou
        _conferir_banco()
    banco.migrar()  # normalmente não há nada a fazer; termina o que uma queda de energia interrompeu

    import uvicorn

    from app.config import get_settings
    from app.main import app

    comum.PEDIDO_PARAR.unlink(missing_ok=True)
    with reservar_porta(comum.PORTA_PAM) as porta:
        numero = porta.getsockname()[1]
        gravar(comum.ARQUIVO_PORTA, str(numero))
        get_settings().front_url = f"http://127.0.0.1:{numero}"  # base do link de "Esqueci minha senha"
        servidor = uvicorn.Server(uvicorn.Config(app, log_config=None, access_log=False, timeout_graceful_shutdown=10))

        def vigiar() -> None:
            while not servidor.should_exit:
                if mostrar and servidor.started:
                    abrir_tela()
                    break
                time.sleep(0.2)
            while not servidor.should_exit:
                if comum.PEDIDO_PARAR.exists():
                    log.info("Pedido para desligar")
                    servidor.should_exit = True
                time.sleep(0.5)

        threading.Thread(target=vigiar, name="vigia", daemon=True).start()
        log.info("Pet Agro no ar em http://127.0.0.1:%s", numero)
        servidor.run(sockets=[porta])
        if not servidor.started:
            raise ErroPam("O Pet Agro não conseguiu ligar.")
    log.info("Pet Agro desligado")


def principal(argumentos: list[str]) -> int:
    configurar_log("pam")
    banco.limpar_variaveis()
    mostrar = "--segundo-plano" not in argumentos
    limite = time.monotonic() + ESPERA_OUTRO
    try:
        while True:
            if pam_no_ar():
                if mostrar:
                    abrir_tela()
                return 0
            with Trava() as trava:
                if trava.tentar():
                    ligar(trava, mostrar)
                    return 0
            # Alguém tem a trava e ainda não responde: outro clique ligando agora, ou uma atualização em andamento.
            if time.monotonic() > limite:
                raise ErroPam("O Pet Agro está demorando para abrir. Reinicie o computador e tente de novo.")
            time.sleep(1)
    except ErroPam as e:
        log.error("%s", e)
        mensagem(str(e))
    except Exception as e:  # noqa: BLE001 — sem janela, um erro calado pareceria que o clique não funcionou
        log.exception("Erro ao ligar")
        mensagem(f"O Pet Agro não conseguiu abrir ({type(e).__name__}). Detalhes em {comum.PASTA_LOGS / 'pam.log'}.")
    return 1


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
