"""Versão nova do Pet Agro pelo GitHub: procura, baixa, confere e abre o instalador.

A loja só recebe o que foi publicado como Release (não cada commit). Nada é instalado sem um clique e sem a permissão
do Windows; se qualquer passo falhar, a versão atual continua funcionando."""

import ctypes
import hashlib
import json
import logging
import re
import shutil
import ssl
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Literal

import certifi

from app.caminhos import INSTALADO, PASTA_DADOS, VERSAO

log = logging.getLogger("pam.atualizacao")

REPOSITORIO = "VitorPrange/super-dev-09-curso-tcc"
# Arquivo publicado junto com cada versão. Não é a API do GitHub de propósito: ela aceita 60 consultas por hora por
# endereço de internet, e muitos provedores dividem o mesmo endereço entre vários clientes.
URL_ULTIMA = f"https://github.com/{REPOSITORIO}/releases/latest/download/versao.json"
PREFIXO_DOWNLOAD = f"https://github.com/{REPOSITORIO}/releases/download/"
PASTA = PASTA_DADOS / "atualizacoes"
RESULTADO = PASTA / "resultado.json"  # escrito pelo instalador no fim
ESPACO_MINIMO = 2 * 1024**3  # instalador + versão nova ao lado da antiga + backup
TAMANHO_MAXIMO = 2 * 1024**3

Fase = Literal["parado", "baixando", "permissao", "instalando"]


class ErroAtualizacao(Exception):
    """Mensagem pronta para a tela."""


@dataclass(frozen=True)
class Versao:
    numero: str
    url: str
    tamanho: int
    sha256: str
    novidades: str


@dataclass
class Estado:
    disponivel: Versao | None = None
    verificado_em: datetime | None = None
    fase: Fase = "parado"
    progresso: int = 0  # 0 a 100
    erro: str | None = None
    trava: threading.Lock = field(default_factory=threading.Lock)


estado = Estado()


def numeros(versao: str) -> tuple[int, int, int] | None:
    """ "v1.10.2" -> (1, 10, 2). Compara como número: 1.10 é mais nova que 1.9. Fora do formato, None."""
    m = re.fullmatch(r"v?(\d{1,5})\.(\d{1,5})\.(\d{1,5})", versao.strip())
    return (int(m[1]), int(m[2]), int(m[3])) if m else None


def contexto_tls() -> ssl.SSLContext:
    """Certificados do Windows (antivírus que inspecionam HTTPS instalam o deles lá) e os do certifi."""
    contexto = ssl.create_default_context()
    contexto.load_verify_locations(certifi.where())
    return contexto


def _abrir(url: str, aceitar: str):
    pedido = urllib.request.Request(url, headers={"User-Agent": "Pet-Agro", "Accept": aceitar})
    return urllib.request.urlopen(pedido, timeout=30, context=contexto_tls())


def ler_publicada(dados: dict) -> Versao | None:
    """Do versao.json para a versão. None se algo nele não serve. O endereço é montado aqui, não vem do arquivo."""
    n = numeros(str(dados.get("versao") or ""))
    sha256 = str(dados.get("sha256") or "").lower()
    tamanho = dados.get("tamanho")
    if n is None or not re.fullmatch(r"[0-9a-f]{64}", sha256):
        return None
    if not isinstance(tamanho, int) or not 0 < tamanho <= TAMANHO_MAXIMO:
        return None
    numero = ".".join(map(str, n))
    url = f"{PREFIXO_DOWNLOAD}v{numero}/Instalar-PAM-Agro-{numero}.exe"
    return Versao(numero, url, tamanho, sha256, str(dados.get("novidades") or "")[:4000])


def verificar() -> None:
    """Pergunta ao GitHub. Sem internet, não é erro para a loja: fica para a próxima vez."""
    try:
        with _abrir(URL_ULTIMA, "application/json") as r:
            nova = ler_publicada(json.loads(r.read(1_000_000)))
    except urllib.error.HTTPError as e:
        if e.code != 404:  # 404: nenhuma versão publicada ainda
            log.warning("GitHub respondeu %s", e.code)
            raise ErroAtualizacao("O GitHub não respondeu agora. Tente mais tarde.") from e
        nova = None
    except (OSError, ValueError, AttributeError) as e:
        log.info("Sem resposta do GitHub: %s", e)
        raise ErroAtualizacao("Não consegui consultar. Veja se o computador está com internet.") from e
    atual = numeros(VERSAO)
    estado.disponivel = nova if nova and atual and (numeros(nova.numero) or atual) > atual else None
    estado.verificado_em = datetime.now()


def verificar_em_segundo_plano() -> None:
    try:
        verificar()
    except ErroAtualizacao as e:
        log.info("%s", e)


def baixar(versao: Versao) -> Path:
    """Baixa para um arquivo provisório e só dá o nome final depois de conferir tamanho e SHA-256."""
    PASTA.mkdir(parents=True, exist_ok=True)
    destino = PASTA / f"Instalar-PAM-Agro-{versao.numero}.exe"
    if destino.exists() and _confere(destino, versao):
        return destino
    for velho in [*PASTA.glob("*.parcial"), *PASTA.glob("Instalar-PAM-Agro-*.exe")]:
        velho.unlink(missing_ok=True)
    if shutil.disk_usage(PASTA).free < ESPACO_MINIMO:
        raise ErroAtualizacao("Falta espaço no disco: libere pelo menos 2 GB e tente de novo.")
    parcial = destino.with_suffix(".parcial")
    recebido = 0
    try:
        with _abrir(versao.url, "application/octet-stream") as r, parcial.open("wb") as f:
            while bloco := r.read(256 * 1024):
                recebido += len(bloco)
                if recebido > versao.tamanho:
                    break
                f.write(bloco)
                estado.progresso = recebido * 100 // versao.tamanho
        if recebido != versao.tamanho or not _confere(parcial, versao):
            raise ErroAtualizacao("O download veio incompleto. Nada foi alterado; tente de novo.")
        parcial.replace(destino)
    except ErroAtualizacao:
        raise
    except Exception as e:  # rede, disco cheio, http.client.IncompleteRead…
        log.warning("Download falhou: %s", e)
        raise ErroAtualizacao("O download parou no meio. Nada foi alterado; tente de novo.") from e
    finally:
        parcial.unlink(missing_ok=True)
    return destino


def _confere(arquivo: Path, versao: Versao) -> bool:
    if arquivo.stat().st_size != versao.tamanho:
        return False
    with arquivo.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == versao.sha256


def iniciar() -> None:
    """Botão "Atualizar agora": baixa e instala em segundo plano; a tela acompanha pelo estado."""
    if not INSTALADO:
        raise ErroAtualizacao("No computador de desenvolvimento, atualize pelo Git.")
    with estado.trava:
        if estado.fase != "parado":
            raise ErroAtualizacao("A atualização já está em andamento.")
        if estado.disponivel is None:
            raise ErroAtualizacao("O Pet Agro já está na versão mais nova.")
        versao = estado.disponivel
        estado.fase, estado.progresso, estado.erro = "baixando", 0, None
    threading.Thread(target=_atualizar, args=(versao,), name="atualizacao", daemon=True).start()


def _atualizar(versao: Versao) -> None:
    try:
        instalador = baixar(versao)
        RESULTADO.unlink(missing_ok=True)
        estado.fase = "permissao"
        codigo = _instalar(instalador)
        # Se deu certo, o instalador desligou este servidor e nunca chegamos aqui.
        log.error("O instalador terminou com código %s sem atualizar", codigo)
        estado.erro = "A atualização não foi feita. O Pet Agro continua na versão atual."
    except ErroAtualizacao as e:
        estado.erro = str(e)
    except Exception:  # noqa: BLE001 — a tela não pode ficar presa em "baixando"
        log.exception("Atualização falhou")
        estado.erro = "A atualização falhou. O Pet Agro continua na versão atual."
    finally:
        estado.fase = "parado"


class _Execucao(ctypes.Structure):  # SHELLEXECUTEINFOW
    _fields_ = [
        ("cbSize", ctypes.c_ulong), ("fMask", ctypes.c_ulong), ("hwnd", ctypes.c_void_p),
        ("lpVerb", ctypes.c_wchar_p), ("lpFile", ctypes.c_wchar_p), ("lpParameters", ctypes.c_wchar_p),
        ("lpDirectory", ctypes.c_wchar_p), ("nShow", ctypes.c_int), ("hInstApp", ctypes.c_void_p),
        ("lpIDList", ctypes.c_void_p), ("lpClass", ctypes.c_wchar_p), ("hkeyClass", ctypes.c_void_p),
        ("dwHotKey", ctypes.c_ulong), ("hIcon", ctypes.c_void_p), ("hProcess", ctypes.c_void_p),
    ]


def executar_como_administrador(programa: Path, argumentos: str) -> int:
    """Abre com a janela de permissão do Windows e espera terminar. Devolve o código de saída."""
    if sys.platform != "win32":
        raise ErroAtualizacao("Só funciona no Windows.")
    SEE_MASK_NOCLOSEPROCESS, SW_SHOWNORMAL, ERRO_CANCELADO = 0x40, 1, 1223
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    kernel32.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    info = _Execucao(
        cbSize=ctypes.sizeof(_Execucao), fMask=SEE_MASK_NOCLOSEPROCESS, lpVerb="runas", lpFile=str(programa),
        lpParameters=argumentos, lpDirectory=str(programa.parent), nShow=SW_SHOWNORMAL,
    )
    if not shell32.ShellExecuteExW(ctypes.byref(info)):
        if ctypes.get_last_error() == ERRO_CANCELADO:
            raise ErroAtualizacao("A permissão do Windows não foi dada. Nada foi alterado; tente de novo quando quiser.")
        raise ErroAtualizacao("O Windows não deixou abrir o instalador. O antivírus pode ter bloqueado.")
    estado.fase = "instalando"
    codigo = ctypes.c_ulong()
    try:
        while kernel32.WaitForSingleObject(info.hProcess, 0):
            time.sleep(0.5)
        kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(codigo))
    finally:
        kernel32.CloseHandle(info.hProcess)
    return codigo.value


def _instalar(instalador: Path) -> int:
    return executar_como_administrador(instalador, "/SILENT /SUPPRESSMSGBOXES /NORESTART /ATUALIZACAO=1")


def limpar_instalados() -> None:
    """Ao ligar: apaga o instalador da versão que já está rodando (centenas de MB)."""
    atual = numeros(VERSAO)
    for arquivo in PASTA.glob("Instalar-PAM-Agro-*.exe"):
        n = numeros(arquivo.stem.removeprefix("Instalar-PAM-Agro-"))
        if atual is None or n is None or n > atual:
            continue
        try:
            arquivo.unlink()
        except OSError:
            log.info("%s ainda em uso; apago da próxima vez", arquivo.name)


def ultimo_resultado() -> dict | None:
    """O que o instalador deixou escrito: {"ok": bool, "versao": "1.0.1", "mensagem": "…"}."""
    try:
        dados = json.loads(RESULTADO.read_text(encoding="utf-8"))
        return {"ok": bool(dados["ok"]), "versao": str(dados["versao"]), "mensagem": str(dados["mensagem"])}
    except (OSError, ValueError, KeyError, TypeError):
        return None
