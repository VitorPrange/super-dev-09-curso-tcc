"""Peças usadas pelo servidor e pelo suporte: log, mensagens, trava e portas."""

import ctypes
import json
import logging
import msvcrt
import os
import socket
import subprocess
import sys
import time
import urllib.request
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType

from app.caminhos import PASTA_DADOS, PASTA_PROGRAMA

PASTA_LOGS = PASTA_DADOS / "logs"
PASTA_EXE = PASTA_PROGRAMA.parent  # onde estão PAMAgro.exe, PAMAgro-Suporte.exe e mysql/
ARQUIVO_PORTA = PASTA_DADOS / "porta.txt"
PEDIDO_PARAR = PASTA_DADOS / "parar.txt"
PORTA_PAM = 8420
PORTA_BANCO = 3307
SEM_JANELA = subprocess.CREATE_NO_WINDOW


class ErroPam(Exception):
    """Mensagem pronta para quem está na frente do computador."""


def configurar_log(nome: str) -> None:
    """Log em arquivo, com tamanho máximo. Sem janela, o Windows não dá stdout nem stderr: vão para o log também."""
    PASTA_LOGS.mkdir(parents=True, exist_ok=True)
    destino = PASTA_LOGS / f"{nome}.log"
    try:
        saida: logging.Handler = RotatingFileHandler(destino, maxBytes=2_000_000, backupCount=4, encoding="utf-8")
    except OSError:  # aberto por outro usuário do Windows
        saida = logging.FileHandler(PASTA_LOGS / f"{nome}-{os.getpid()}.log", encoding="utf-8")
    saida.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[saida], force=True)
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115


def mensagem(texto: str, *, pergunta: bool = False) -> bool:
    """Janela do Windows. Com `pergunta`, devolve True para "Sim". Nos testes automáticos (PAM_SEM_JANELA), só registra."""
    logging.getLogger("pam").warning("Mensagem: %s", texto)
    if os.environ.get("PAM_SEM_JANELA"):
        return False
    MB_YESNO, MB_ICONWARNING, MB_SETFOREGROUND, IDYES = 0x4, 0x30, 0x10000, 6
    estilo = MB_ICONWARNING | MB_SETFOREGROUND | (MB_YESNO if pergunta else 0)
    return ctypes.windll.user32.MessageBoxW(None, texto, "Pet Agro", estilo) == IDYES


class Trava:
    """Um só por vez: o servidor, o preparo do banco ou a restauração.

    O Windows solta a trava sozinho se o programa cair, então nunca sobra uma trava velha. Vale também entre usuários
    diferentes do Windows, porque o arquivo fica na pasta de dados."""

    def __init__(self, caminho: Path | None = None) -> None:
        self.caminho = caminho or PASTA_DADOS / "pam.lock"
        self._arquivo: int | None = None

    def tentar(self) -> bool:
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.caminho, os.O_RDWR | os.O_CREAT)
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except OSError:
            os.close(fd)
            return False
        self._arquivo = fd
        return True

    def esperar(self, segundos: float) -> bool:
        limite = time.monotonic() + segundos
        while not self.tentar():
            if time.monotonic() > limite:
                return False
            time.sleep(0.3)
        return True

    def soltar(self) -> None:
        if self._arquivo is not None:
            os.lseek(self._arquivo, 0, os.SEEK_SET)
            msvcrt.locking(self._arquivo, msvcrt.LK_UNLCK, 1)
            os.close(self._arquivo)
            self._arquivo = None

    def __enter__(self) -> "Trava":
        return self

    def __exit__(self, t: type[BaseException] | None, e: BaseException | None, tb: TracebackType | None) -> None:
        self.soltar()


def reservar_porta(preferida: int, quantas: int = 60) -> socket.socket:
    """Um socket já preso na primeira porta livre, só neste computador.

    SO_EXCLUSIVEADDRUSE: no Windows, sem isso dois programas podem dividir a mesma porta. Porta reservada pelo próprio
    Windows (Hyper-V) dá erro ao prender, como a ocupada, e também é pulada."""
    for porta in range(preferida, min(preferida + quantas, 65535)):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            s.bind(("127.0.0.1", porta))
            return s
        except OSError:
            s.close()
    raise ErroPam("Não achei uma porta livre neste computador. Reinicie o Windows e tente de novo.")


def porta_livre(preferida: int) -> int:
    with reservar_porta(preferida) as s:
        return s.getsockname()[1]


def ler_porta() -> int:
    try:
        porta = int(ARQUIVO_PORTA.read_text(encoding="utf-8"))
        return porta if 1024 <= porta < 65535 else PORTA_PAM
    except (OSError, ValueError):
        return PORTA_PAM


def pam_no_ar(porta: int | None = None) -> bool:
    """O Pet Agro responde? Outro programa na mesma porta não conta."""
    try:
        abridor = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # nunca pelo proxy da rede
        with abridor.open(f"http://127.0.0.1:{porta or ler_porta()}/api/health", timeout=3) as r:
            return json.loads(r.read(10_000)).get("app") == "pam-agro"
    except (OSError, ValueError, AttributeError):
        return False


def gravar(arquivo: Path, texto: str) -> None:
    """Grava por inteiro ou não grava: uma queda de energia não deixa o arquivo pela metade."""
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    provisorio = arquivo.with_name(arquivo.name + ".novo")
    with provisorio.open("w", encoding="utf-8", newline="\n") as f:
        f.write(texto)
        f.flush()
        os.fsync(f.fileno())
    os.replace(provisorio, arquivo)
