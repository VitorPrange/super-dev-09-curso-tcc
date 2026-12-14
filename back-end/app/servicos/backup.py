"""Backup e restauração do banco com os programas do próprio MySQL (mysqldump e mysql).

Um arquivo só ganha o nome final depois de conferido, e os antigos só são apagados depois disso: um backup ruim nunca
toma o lugar de um bom. A senha vai por variável de ambiente, nunca na linha de comando."""

import gzip
import logging
import os
import shutil
import subprocess
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

import pymysql
from sqlalchemy.engine import URL, make_url

from app.caminhos import INSTALADO, PASTA_DADOS, PASTA_PROGRAMA
from app.config import get_settings

log = logging.getLogger("pam.backup")

PASTA = PASTA_DADOS / "backups"
MANTER = 30  # diários e feitos pela tela
MANTER_SEGURANCA = 10  # os "antes-de-…": contados à parte, para o dia a dia não empurrar o da última atualização
ESPACO_MINIMO = 300 * 1024 * 1024
FIM = b"-- Dump completed"
_SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_trava = threading.Lock()

ultimo_erro: str | None = None  # a tela Sistema mostra


class ErroBackup(Exception):
    """Mensagem pronta para a tela."""


def pasta_mysql() -> Path:
    """A pasta bin do MySQL: a que vem com o Pet Agro ou, em desenvolvimento, a instalada na máquina."""
    if INSTALADO:
        return PASTA_PROGRAMA.parent / "mysql" / "bin"
    if achado := shutil.which("mysqldump"):
        return Path(achado).parent
    pastas = sorted(Path(r"C:\Program Files\MySQL").glob("MySQL Server */bin"))
    if not pastas:
        raise ErroBackup("Não achei os programas do MySQL neste computador.")
    return pastas[-1]


def _url(url: str | None) -> URL:
    return make_url(url or get_settings().database_url)


def _comando(programa: str, url: URL) -> list[str]:
    # --no-defaults tem que ser o primeiro: ignora um my.ini de outro programa no computador.
    return [
        str(pasta_mysql() / programa), "--no-defaults", f"--host={url.host}", f"--port={url.port or 3306}",
        f"--user={url.username}", "--default-character-set=utf8mb4",
    ]


def _ambiente(url: URL) -> dict[str, str]:
    return os.environ | {"MYSQL_PWD": url.password or ""}


def conferir(arquivo: Path) -> None:
    """Lê o arquivo inteiro: o gzip acusa corte e corrupção; a última linha prova que o mysqldump terminou."""
    fim = b""
    do_pam = False
    try:
        with gzip.open(arquivo, "rb") as f:
            while bloco := f.read(1024 * 1024):
                # junta com o fim do bloco anterior, para achar textos partidos entre dois blocos
                do_pam = do_pam or b"CREATE TABLE `alembic_version`" in fim + bloco
                fim = (fim + bloco)[-200:]
    except (OSError, EOFError) as e:
        raise ErroBackup(f"O backup {arquivo.name} está danificado ou incompleto.") from e
    if FIM not in fim:
        raise ErroBackup(f"O backup {arquivo.name} está incompleto.")
    if not do_pam:
        raise ErroBackup(f"O arquivo {arquivo.name} não é um backup do Pet Agro.")


def criar(motivo: str = "manual", url: str | None = None) -> Path:
    """Faz o backup agora. `motivo` vai no nome: diario, manual, antes-de-atualizar, antes-de-restaurar."""
    global ultimo_erro
    with _trava:
        try:
            arquivo = _criar(motivo, _url(url))
        except ErroBackup as e:
            ultimo_erro = str(e)
            raise
        except OSError as e:
            ultimo_erro = f"Não consegui gravar o backup: {e.strerror or e}"
            raise ErroBackup(ultimo_erro) from e
        ultimo_erro = None
        _podar()
        return arquivo


def _criar(motivo: str, url: URL) -> Path:
    PASTA.mkdir(parents=True, exist_ok=True)
    for resto in PASTA.glob("*.parcial"):  # de uma queda de energia
        resto.unlink(missing_ok=True)
    if shutil.disk_usage(PASTA).free < ESPACO_MINIMO:
        raise ErroBackup("O disco está quase cheio: libere espaço para o Pet Agro conseguir fazer o backup.")
    destino = PASTA / f"pam_agro-{datetime.now():%Y-%m-%d_%H%M%S}-{motivo}.sql.gz"
    if destino.exists():  # dois no mesmo segundo
        destino = destino.with_name(destino.name.replace(".sql.gz", f"-{datetime.now():%f}.sql.gz"))
    parcial = destino.with_name(destino.name + ".parcial")
    comando = _comando("mysqldump.exe", url) + [
        # foto única do banco, sem parar as vendas
        "--single-transaction", "--no-tablespaces", "--set-gtid-purged=OFF", "--routines", "--triggers", "--hex-blob",
        str(url.database),
    ]
    try:
        with tempfile.TemporaryFile() as erros:
            processo = subprocess.Popen(
                comando, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=erros, env=_ambiente(url),
                creationflags=_SEM_JANELA,
            )
            assert processo.stdout is not None
            try:
                with gzip.open(parcial, "wb", compresslevel=6) as saida:
                    shutil.copyfileobj(processo.stdout, saida, 1024 * 1024)
            except BaseException:
                processo.kill()
                raise
            finally:
                processo.stdout.close()
                codigo = processo.wait()
            erros.seek(0)
            texto = erros.read().decode("utf-8", "replace").strip()
        if codigo != 0:
            log.error("mysqldump terminou com %s: %s", codigo, texto)
            raise ErroBackup("O banco não respondeu ao backup. Veja se o Pet Agro está funcionando e tente de novo.")
        conferir(parcial)
        os.replace(parcial, destino)
    finally:
        parcial.unlink(missing_ok=True)
    log.info("Backup feito: %s (%s bytes)", destino.name, destino.stat().st_size)
    return destino


def listar() -> list[Path]:
    """Do mais novo para o mais antigo (o nome começa pela data)."""
    return sorted(PASTA.glob("pam_agro-*.sql.gz"), reverse=True)


def _podar() -> None:
    seguranca = [a for a in listar() if "-antes-de-" in a.name]
    comuns = [a for a in listar() if "-antes-de-" not in a.name]
    em_uso = _marca().read_text(encoding="utf-8").strip() if _marca().exists() else ""
    for velho in comuns[MANTER:] + seguranca[MANTER_SEGURANCA:]:
        if velho.name == em_uso:
            continue
        try:
            velho.unlink()
        except OSError:
            log.warning("Não consegui apagar o backup antigo %s", velho.name)


def falta_o_de_hoje() -> bool:
    """Verdadeiro se não há backup das últimas 24 horas. Data no futuro (relógio errado) não conta como feito."""
    agora = datetime.now()
    for arquivo in listar():
        feito = datetime.fromtimestamp(arquivo.stat().st_mtime)
        if agora - timedelta(hours=24) < feito <= agora + timedelta(minutes=5):
            return False
    return True


def importar(arquivo: Path, url: str | None = None) -> None:
    """Troca TODO o conteúdo do banco pelo do arquivo. Use `restaurar`, que guarda o estado atual antes."""
    conferir(arquivo)
    destino = _url(url)
    # Recomeça do zero: tabelas criadas por uma versão mais nova não podem sobrar no banco restaurado.
    conexao = pymysql.connect(
        host=destino.host or "127.0.0.1", port=destino.port or 3306, user=destino.username or "",
        password=destino.password or "", autocommit=True,
    )
    with conexao, conexao.cursor() as c:
        c.execute(f"DROP DATABASE IF EXISTS `{destino.database}`")
        c.execute(f"CREATE DATABASE `{destino.database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
    with tempfile.TemporaryFile() as erros:
        processo = subprocess.Popen(
            _comando("mysql.exe", destino) + [str(destino.database)], stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL, stderr=erros, env=_ambiente(destino), creationflags=_SEM_JANELA,
        )
        assert processo.stdin is not None
        try:
            with gzip.open(arquivo, "rb") as f:
                shutil.copyfileobj(f, processo.stdin, 1024 * 1024)
            processo.stdin.close()
        except OSError:
            pass  # o mysql parou antes do fim: o código de saída conta o motivo
        codigo = processo.wait()
        erros.seek(0)
        texto = erros.read().decode("utf-8", "replace").strip()
    if codigo != 0:
        log.error("mysql terminou com %s ao restaurar: %s", codigo, texto)
        raise ErroBackup(f"Não consegui restaurar {arquivo.name}.")


def restaurar(arquivo: Path, url: str | None = None, *, sem_seguranca: bool = False) -> Path | None:
    """Restaura o arquivo; se falhar no meio, volta o estado de antes. Devolve o backup de segurança feito.

    `sem_seguranca`: só quando o banco atual está tão quebrado que nem o backup dele sai."""
    conferir(arquivo)  # antes de mexer em qualquer coisa
    seguranca = None if sem_seguranca else criar("antes-de-restaurar", url)
    with protegido_por(seguranca or arquivo, url):
        importar(arquivo, url)
    return seguranca


def _marca() -> Path:
    return PASTA / "voltar-para.txt"


@contextmanager
def protegido_por(copia: Path, url: str | None = None) -> Iterator[None]:
    """Para restaurar e migrar: se o bloco falhar, o banco volta a ser o da `copia`.

    Enquanto o bloco roda, uma marca no disco diz para qual backup voltar. Se a energia cair no meio, a marca fica, e
    `resolver_pendencia` conserta o banco antes de alguém usar o Pet Agro."""
    _marca().write_text(copia.name, encoding="utf-8")
    try:
        yield
    except BaseException:
        importar(copia, url)
        _marca().unlink(missing_ok=True)
        raise
    _marca().unlink(missing_ok=True)


def resolver_pendencia(url: str | None = None) -> str | None:
    """Chamada antes de abrir o Pet Agro. Devolve o nome do backup para o qual voltou, se precisou."""
    if not _marca().exists():
        return None
    nome = _marca().read_text(encoding="utf-8").strip()
    arquivo = PASTA / nome
    if not nome or arquivo.parent != PASTA or not arquivo.exists():
        raise ErroBackup(f"Uma atualização foi interrompida e o backup {nome or '(sem nome)'} não está na pasta de backups.")
    importar(arquivo, url)
    _marca().unlink(missing_ok=True)
    log.warning("Operação interrompida desfeita: o banco voltou para %s", nome)
    return nome
