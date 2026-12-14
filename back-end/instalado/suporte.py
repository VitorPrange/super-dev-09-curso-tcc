"""PAMAgro-Suporte.exe: para o instalador e para quem cuida do Pet Agro. Sem argumentos, mostra um menu.

    preparar            cria, conserta e migra o banco (administrador)
    parar               desliga o Pet Agro; com --banco, desliga também o banco (administrador)
    remover-servico     tira o serviço do banco; os dados ficam (administrador)
    backup              faz um backup agora
    restaurar [arquivo] troca os dados pelos de um backup
    trocar-senha        cria uma conta ou troca a senha de uma
    situacao            mostra o que está certo e o que não está
"""

import ctypes
import json
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from app.caminhos import VERSAO
from instalado import banco, comum
from instalado.comum import ErroPam, Trava, configurar_log, gravar

log = logging.getLogger("pam.suporte")


def parar_servidor() -> None:
    """Pede para desligar (termina o que está fazendo) e, se não atender, encerra. O banco desfaz o que ficou no meio."""
    trava = Trava()
    if not trava.tentar():
        gravar(comum.PEDIDO_PARAR, "")
        trava.esperar(25)
    trava.soltar()
    # Também os que estavam esperando a vez: com um deles aberto, o Windows não deixa trocar os arquivos.
    # Sem /T: o instalador de uma atualização é "filho" do PAMAgro.exe e seria encerrado junto.
    banco.rodar("taskkill.exe", "/F", "/IM", "PAMAgro.exe")
    comum.PEDIDO_PARAR.unlink(missing_ok=True)


def _com_trava() -> Trava:
    parar_servidor()
    trava = Trava()
    if not trava.esperar(60):
        raise ErroPam("O Pet Agro está ocupado com outra tarefa. Espere um minuto e tente de novo.")
    return trava


def _resultado(ok: bool, texto: str) -> None:
    """Para a tela e para o instalador mostrarem como terminou."""
    from app.servicos.atualizacao import RESULTADO

    if "--manter-resultado" in sys.argv:  # o instalador voltando para a versão anterior: vale o motivo da falha
        return
    # Com BOM: é assim que o Inno Setup reconhece os acentos.
    gravar(comum.PASTA_LOGS / "resultado.txt", "\ufeff" + texto + "\n")
    gravar(RESULTADO, json.dumps({"ok": ok, "versao": VERSAO, "mensagem": texto}, ensure_ascii=False))


def preparar() -> None:
    with _com_trava():
        try:
            banco.preparar(banco.Servico())
        except Exception as e:
            log.exception("Preparo falhou")
            motivo = str(e) if type(e).__name__.startswith("Erro") else f"Erro inesperado ({type(e).__name__})."
            _resultado(False, f"A versão {VERSAO} não foi instalada, e os dados não mudaram. {motivo}")
            raise
        _resultado(True, f"O Pet Agro está na versão {VERSAO}.")
        # Diz ao próximo instalador que esta versão funciona e pode servir de volta se a nova falhar.
        (comum.PASTA_EXE / "completo.txt").write_text(VERSAO, encoding="utf-8")


def restaurar(arquivo: str | None = None) -> None:
    from app.servicos import backup

    if arquivo:
        escolhido = Path(arquivo)
        if not escolhido.exists():
            escolhido = backup.PASTA / arquivo
    else:
        opcoes = backup.listar()
        if not opcoes:
            raise ErroPam(f"Nenhum backup em {backup.PASTA}.")
        for i, a in enumerate(opcoes, 1):
            print(f"  {i:>2}. {datetime.fromtimestamp(a.stat().st_mtime):%d/%m/%Y %H:%M}  {a.name}")
        resposta = input("Número do backup (vazio cancela): ").strip()
        if not resposta.isdigit() or not 1 <= int(resposta) <= len(opcoes):
            print("Nada foi alterado.")
            return
        escolhido = opcoes[int(resposta) - 1]
    if not escolhido.exists():
        raise ErroPam(f"Não achei {escolhido}.")
    backup.conferir(escolhido)
    if "--sim" not in sys.argv:
        print(f"\nOs dados atuais serão trocados pelos de {escolhido.name}.")
        print("O que foi lançado depois desse backup some da tela. Antes, o Pet Agro guarda uma cópia do estado atual.")
        if input('Digite RESTAURAR para continuar: ').strip() != "RESTAURAR":
            print("Nada foi alterado.")
            return
    with _com_trava():
        if backup.PASTA.joinpath("voltar-para.txt").exists():
            backup.resolver_pendencia()
        try:
            seguranca = backup.restaurar(escolhido)
        except backup.ErroBackup as e:
            if backup.ultimo_erro is None or "--sim" in sys.argv:
                raise
            print(f"\nNão consegui copiar o estado atual: {e}")
            if input("Digite CONTINUAR para restaurar mesmo assim: ").strip() != "CONTINUAR":
                print("Nada foi alterado.")
                return
            seguranca = backup.restaurar(escolhido, sem_seguranca=True)
        banco.migrar()  # o backup pode ser de uma versão anterior
    print("Pronto. Abra o Pet Agro pelo ícone.")
    if seguranca:
        print(f"O estado de antes ficou em {seguranca.name}.")


def fazer_backup() -> None:
    from app.servicos import backup

    print(f"Backup feito: {backup.criar('manual')}")


def trocar_senha() -> None:
    from scripts.criar_usuario import main

    main()


def situacao() -> None:
    for linha in banco.diagnostico():
        print(f"  {linha}")
    porta = comum.ler_porta()
    print(f"  Pet Agro: {'no ar' if comum.pam_no_ar(porta) else 'DESLIGADO'} (http://127.0.0.1:{porta})")


def consertar() -> None:
    if ctypes.windll.shell32.IsUserAnAdmin():
        preparar()
    else:
        from app.servicos.atualizacao import executar_como_administrador

        if executar_como_administrador(comum.PASTA_EXE / "PAMAgro-Suporte.exe", "preparar"):
            raise ErroPam(f"Não deu para consertar. Detalhes em {comum.PASTA_LOGS / 'suporte.log'}.")
    print("Pronto. Abra o Pet Agro pelo ícone.")


def abrir_pasta() -> None:
    from app.servicos import backup

    backup.PASTA.mkdir(parents=True, exist_ok=True)
    os.startfile(backup.PASTA)


MENU = [
    ("Ver se está tudo certo", situacao), ("Trocar a senha de uma conta", trocar_senha),
    ("Fazer backup agora", fazer_backup), ("Abrir a pasta de backups", abrir_pasta),
    ("Restaurar um backup", restaurar), ("Consertar o Pet Agro", consertar),
]


def menu() -> None:
    while True:
        print(f"\nPAM Agro - Suporte (versão {VERSAO})")
        for i, (nome, _) in enumerate(MENU, 1):
            print(f"  {i}. {nome}")
        print("  0. Sair")
        resposta = input("Opção: ").strip()
        if resposta in ("0", ""):
            return
        if resposta.isdigit() and 1 <= int(resposta) <= len(MENU):
            print()
            _executar(MENU[int(resposta) - 1][1])


def _executar(tarefa, *argumentos: str) -> int:
    """Código de saída: 0 certo, 1 erro, 3 dados de uma versão mais nova (o instalador trata à parte)."""
    from app.servicos.atualizacao import ErroAtualizacao
    from app.servicos.backup import ErroBackup

    try:
        tarefa(*argumentos)
        return 0
    except (ErroPam, ErroBackup, ErroAtualizacao) as e:
        log.error("%s", e)
        print(f"ERRO: {e}")
        if isinstance(e, banco.DadosMaisNovos):
            return 3
    except (KeyboardInterrupt, EOFError):
        print("\nCancelado.")
    except Exception as e:  # noqa: BLE001
        log.exception("Erro inesperado")
        print(f"ERRO inesperado ({type(e).__name__}): {e}\nDetalhes em {comum.PASTA_LOGS / 'suporte.log'}")
    return 1


def parar() -> None:
    parar_servidor()
    if "--banco" in sys.argv:
        banco.Servico().parar()


def remover_servico() -> None:
    parar_servidor()
    banco.Servico().remover()


COMANDOS = {
    "preparar": preparar, "parar": parar, "remover-servico": remover_servico, "backup": fazer_backup,
    "restaurar": restaurar, "trocar-senha": trocar_senha, "situacao": situacao,
}


def principal(argumentos: list[str]) -> int:
    for saida in (sys.stdout, sys.stderr):
        if saida is not None:
            saida.reconfigure(errors="replace")  # um acento que o terminal não conhece não pode derrubar o comando
    configurar_log("suporte")
    banco.limpar_variaveis()
    nomes = [a for a in argumentos if not a.startswith("--")]
    if not nomes:
        menu()
        return 0
    if nomes[0] not in COMANDOS:
        print(__doc__)
        return 2
    inicio = time.monotonic()
    codigo = _executar(COMANDOS[nomes[0]], *(nomes[1:] if nomes[0] == "restaurar" else []))
    log.info("%s terminou com %s em %.0f s", nomes[0], codigo, time.monotonic() - inicio)
    return codigo


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
