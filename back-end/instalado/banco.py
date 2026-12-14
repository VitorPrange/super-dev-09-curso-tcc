"""O MySQL que vem com o Pet Agro: criar, ligar, consertar e migrar.

`preparar` roda na instalação, em toda atualização e no "consertar". Cada passo olha o que já existe antes de agir, então
pode ser interrompido e repetido. Regra principal: nunca criar um banco vazio por cima de uma pasta que já tem dados."""

import ctypes
import logging
import os
import re
import secrets
import shutil
import subprocess
import time
import winreg
from pathlib import Path
from typing import Protocol

import pymysql

from app.caminhos import PASTA_DADOS, PASTA_PROGRAMA
from instalado.comum import PASTA_EXE, PASTA_LOGS, PORTA_BANCO, SEM_JANELA, ErroPam, gravar, porta_livre

log = logging.getLogger("pam.banco")

SERVICO = "PAMAgroMySQL"
BANCO = "pam_agro"
USUARIO = "pam_agro"

PASTA = PASTA_DADOS / "mysql"
MY_INI = PASTA / "my.ini"
DADOS = PASTA / "banco"
SENHA_ROOT = PASTA / "root.txt"
PRIMEIRA_VEZ = PASTA / "criando-tabelas.txt"
ENV = PASTA_DADOS / ".env"
NECESSARIOS = ("bin/mysqld.exe", "bin/mysql.exe", "bin/mysqldump.exe", "bin/abseil_dll.dll", "lib/private", "share")


class Motor(Protocol):
    """Quem liga e desliga o MySQL: um serviço do Windows na loja; um processo comum nos testes."""

    def instalar(self) -> None: ...
    def iniciar(self) -> None: ...
    def parar(self) -> None: ...
    def ligado(self) -> bool: ...


def mysql() -> Path:
    return PASTA_EXE / "mysql"


def rodar(*comando: str | Path, limite: int = 120) -> subprocess.CompletedProcess[str]:
    r = subprocess.run(
        [str(c) for c in comando], capture_output=True, text=True, encoding="mbcs", errors="replace",
        stdin=subprocess.DEVNULL, timeout=limite, creationflags=SEM_JANELA, check=False,
    )
    if r.returncode:
        log.info("%s %s: código %s. %s", Path(str(comando[0])).name, comando[1], r.returncode, (r.stdout + r.stderr).strip()[-800:])
    return r


class Servico:
    """O MySQL como serviço do Windows, iniciando com o computador. Precisa de administrador."""

    _chave = rf"SYSTEM\CurrentControlSet\Services\{SERVICO}"

    def _caminho_registrado(self) -> str | None:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, self._chave) as k:
                return str(winreg.QueryValueEx(k, "ImagePath")[0])
        except OSError:
            return None

    def _estado(self) -> int:
        """1 = parado, 4 = rodando, 2 e 3 = no meio; 0 = não existe. Direto do Windows: o texto do sc muda com o idioma."""
        advapi = ctypes.WinDLL("advapi32", use_last_error=True)
        advapi.OpenSCManagerW.restype = advapi.OpenServiceW.restype = ctypes.c_void_p
        advapi.OpenServiceW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_ulong]
        advapi.QueryServiceStatus.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        advapi.CloseServiceHandle.argtypes = [ctypes.c_void_p]
        SC_MANAGER_CONNECT, SERVICE_QUERY_STATUS = 0x1, 0x4
        gerente = advapi.OpenSCManagerW(None, None, SC_MANAGER_CONNECT)
        if not gerente:
            return 0
        servico = advapi.OpenServiceW(gerente, SERVICO, SERVICE_QUERY_STATUS)
        try:
            situacao = (ctypes.c_ulong * 7)()  # SERVICE_STATUS: o segundo número é o estado
            if not servico or not advapi.QueryServiceStatus(servico, ctypes.byref(situacao)):
                return 0
            return situacao[1]
        finally:
            if servico:
                advapi.CloseServiceHandle(servico)
            advapi.CloseServiceHandle(gerente)

    def ligado(self) -> bool:
        return self._estado() == 4

    def instalar(self) -> None:
        atual = self._caminho_registrado()
        if atual and str(mysql()).lower() in atual.lower() and str(MY_INI).lower() in atual.lower():
            return
        if atual:
            self.remover()
        for _ in range(10):
            r = rodar(mysql() / "bin" / "mysqld.exe", "--install", SERVICO, f"--defaults-file={MY_INI}")
            if r.returncode == 0 and self._caminho_registrado():
                break
            time.sleep(2)  # o antigo ainda está "marcado para exclusão"
        else:
            raise ErroPam("O Windows não deixou registrar o banco do Pet Agro. Reinicie o computador e instale de novo.")
        rodar("sc.exe", "description", SERVICO, "Banco de dados do Pet Agro. Sem ele, o Pet Agro não abre.")
        # Caiu: o Windows liga de novo sozinho.
        rodar("sc.exe", "failure", SERVICO, "reset=", "86400", "actions=", "restart/5000/restart/30000/restart/60000")

    def iniciar(self) -> None:
        if not self.ligado():
            rodar("sc.exe", "config", SERVICO, "start=", "auto")  # alguém pode ter desativado
            rodar("sc.exe", "start", SERVICO)

    def parar(self) -> None:
        if self._estado() in (0, 1):
            return
        rodar("sc.exe", "stop", SERVICO)
        limite = time.monotonic() + 120  # desligar direito evita a recuperação na volta
        while self._estado() not in (0, 1):
            if time.monotonic() > limite:
                raise ErroPam("O banco do Pet Agro não desligou. Reinicie o computador e tente de novo.")
            time.sleep(0.5)

    def remover(self) -> None:
        self.parar()
        rodar("sc.exe", "delete", SERVICO)


def conectar(usuario: str, senha: str, porta: int, banco: str | None = None) -> pymysql.Connection:
    return pymysql.connect(
        host="127.0.0.1", port=porta, user=usuario, password=senha, database=banco, autocommit=True, connect_timeout=5,
    )


def porta_configurada() -> int | None:
    try:
        m = re.search(r"^port=(\d+)", MY_INI.read_text(encoding="utf-8"), re.MULTILINE)
        return int(m[1]) if m else None
    except OSError:
        return None


def conferir_programa() -> None:
    if not (str(PASTA) + str(mysql())).isascii():  # só se alguém mudou o ProgramData de lugar
        raise ErroPam(f"O banco do Pet Agro não funciona em pasta com acento no nome ({PASTA}).")
    faltando = [n for n in NECESSARIOS if not (mysql() / n).exists()]
    if faltando:
        raise ErroPam(
            f"Falta um arquivo do Pet Agro ({faltando[0]}). O antivírus pode ter apagado: libere a pasta {PASTA_EXE} nele e "
            "instale de novo."
        )
    try:
        r = rodar(mysql() / "bin" / "mysqld.exe", "--no-defaults", "--version")
    except OSError as e:
        raise ErroPam("O Windows bloqueou o banco do Pet Agro. Veja o antivírus e instale de novo.") from e
    if r.returncode:
        raise ErroPam(
            "O banco do Pet Agro não abre neste Windows. Instale as atualizações do Windows, reinicie e tente de novo. "
            f"(código {r.returncode & 0xFFFFFFFF:#x})"
        )


def _escrever_ini(porta: int, dados: Path | None = None, arquivo: Path | None = None) -> None:
    dados, arquivo = dados or DADOS, arquivo or MY_INI

    def p(c: Path) -> str:
        return str(c).replace("\\", "/")

    gravar(arquivo, f"""# Gerado pelo Pet Agro a cada instalação. Não edite: a mudança se perde.
[mysqld]
basedir="{p(mysql())}"
datadir="{p(dados)}"
port={porta}
bind-address=127.0.0.1
mysqlx=OFF
skip-log-bin
performance_schema=OFF
character-set-server=utf8mb4
collation-server=utf8mb4_0900_ai_ci
max_allowed_packet=64M
log-error="{p(PASTA_LOGS / 'mysql.log')}"
""")


def _proteger_pasta() -> None:
    """Só o Windows e os administradores mexem no banco direto. Grupos pelo número (SID): o nome muda com o idioma."""
    r = rodar(
        "icacls.exe", PASTA, "/inheritance:r", "/grant:r", "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F", "/Q",
    )
    if r.returncode:
        log.warning("Não consegui restringir a pasta do banco")


def _criar_pasta_de_dados() -> bool:
    """Cria o banco numa pasta provisória e renomeia no fim. Devolve True se criou agora."""
    if DADOS.exists():
        if not (DADOS / "mysql.ibd").exists():
            raise ErroPam(
                f"A pasta {DADOS} existe, mas está sem arquivos do banco. Para não arriscar os dados da loja, o Pet Agro não "
                "mexeu nela. Chame o suporte."
            )
        return False
    provisoria = PASTA / "banco.novo"
    if provisoria.exists():  # uma instalação interrompida; aqui nunca houve dados da loja
        shutil.rmtree(provisoria)
    ini = PASTA / "criar.ini"
    _escrever_ini(PORTA_BANCO, provisoria, ini)
    r = rodar(mysql() / "bin" / "mysqld.exe", f"--defaults-file={ini}", "--initialize-insecure", limite=900)
    ini.unlink(missing_ok=True)
    if r.returncode or not (provisoria / "mysql.ibd").exists():
        raise ErroPam("Não consegui criar o banco do Pet Agro. Veja se há espaço no disco e instale de novo.")
    for _ in range(20):  # o antivírus pode segurar um arquivo recém-criado
        try:
            provisoria.rename(DADOS)
            return True
        except PermissionError:
            time.sleep(1)
    raise ErroPam("O antivírus está segurando os arquivos do banco. Espere um minuto e instale de novo.")


def esperar_banco(porta: int, segundos: float = 300) -> None:
    """Espera o MySQL aceitar conexões. Depois de uma queda de energia ele se recupera antes, e isso pode demorar."""
    limite = time.monotonic() + segundos
    while True:
        try:
            conectar("ninguem", "", porta).close()
            return
        except pymysql.err.OperationalError as e:
            if e.args[0] not in (2003, 2013, 1053):  # recusou o usuário: está no ar
                return
        if time.monotonic() > limite:
            raise ErroPam(f"O banco do Pet Agro não ligou. Detalhes em {PASTA_LOGS / 'mysql.log'}.")
        time.sleep(0.5)


def _entra(usuario: str, senha: str, porta: int) -> bool:
    try:
        conectar(usuario, senha, porta).close()
        return True
    except pymysql.err.OperationalError as e:
        if e.args[0] != 1045:
            raise
        return False


def _senha_nova() -> str:
    return secrets.token_hex(24)  # só letras e números: entra em SQL, URL e .env sem escapar


def _senha_do_root(motor: Motor, porta: int) -> str:
    """A senha guardada; na primeira vez, troca a vazia; se o arquivo se perdeu, redefine."""
    guardada = SENHA_ROOT.read_text(encoding="utf-8").strip() if SENHA_ROOT.exists() else ""
    if guardada and _entra("root", guardada, porta):
        return guardada
    senha = guardada or _senha_nova()
    gravar(SENHA_ROOT, senha)  # antes de trocar no banco: uma queda entre os dois passos não perde a senha
    comando = f"ALTER USER 'root'@'localhost' IDENTIFIED BY '{senha}'"
    if _entra("root", "", porta):
        with conectar("root", "", porta) as c:
            c.cursor().execute(comando)
        return senha
    log.warning("Senha do root perdida: redefinindo")
    motor.parar()
    arquivo = PASTA / "redefinir.sql"
    gravar(arquivo, comando + ";\n")
    processo = subprocess.Popen(
        [str(mysql() / "bin" / "mysqld.exe"), f"--defaults-file={MY_INI}", f"--init-file={arquivo}", "--no-monitor"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=SEM_JANELA,
    )
    try:
        esperar_banco(porta)
        with conectar("root", senha, porta) as c:
            c.cursor().execute("SHUTDOWN")
        processo.wait(120)
    finally:
        arquivo.unlink(missing_ok=True)
        if processo.poll() is None:
            processo.kill()
            processo.wait()
    motor.iniciar()
    esperar_banco(porta)
    return senha


def _ler_env() -> dict[str, str]:
    if not ENV.exists():
        return {}
    linhas = ENV.read_text(encoding="utf-8-sig").splitlines()
    return dict(linha.split("=", 1) for linha in linhas if "=" in linha and not linha.lstrip().startswith("#"))


def _gravar_env(novos: dict[str, str]) -> None:
    """Troca só as chaves dadas; o resto (SMTP preenchido à mão, comentários) fica como está."""
    base = ENV if ENV.exists() else PASTA_PROGRAMA / ".env.example"
    linhas = base.read_text(encoding="utf-8-sig").splitlines()
    feitas = set()
    for i, linha in enumerate(linhas):
        chave = linha.split("=", 1)[0].strip()
        if chave in novos:
            linhas[i] = f"{chave}={novos[chave]}"
            feitas.add(chave)
    linhas += [f"{k}={v}" for k, v in novos.items() if k not in feitas]
    gravar(ENV, "\n".join(linhas) + "\n")


def _usuario_do_pam(root: str, porta: int) -> None:
    env = _ler_env()
    m = re.search(rf"//{USUARIO}:([^@/]+)@", env.get("DATABASE_URL", ""))
    senha = m[1] if m and re.fullmatch(r"\w+", m[1]) else _senha_nova()
    with conectar("root", root, porta) as conexao, conexao.cursor() as c:
        c.execute(f"CREATE DATABASE IF NOT EXISTS `{BANCO}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
        c.execute(f"CREATE USER IF NOT EXISTS '{USUARIO}'@'localhost' IDENTIFIED BY '{senha}'")
        c.execute(f"ALTER USER '{USUARIO}'@'localhost' IDENTIFIED BY '{senha}'")
        c.execute(f"GRANT ALL PRIVILEGES ON `{BANCO}`.* TO '{USUARIO}'@'localhost'")
    novos = {"DATABASE_URL": f"mysql+pymysql://{USUARIO}:{senha}@127.0.0.1:{porta}/{BANCO}?charset=utf8mb4", "DATABASE_URL_TEST": ""}
    if len(env.get("JWT_SECRET", "").strip()) < 32:
        novos["JWT_SECRET"] = secrets.token_urlsafe(48)
    if any(env.get(k) != v for k, v in novos.items()):
        _gravar_env(novos)
    from app.config import get_settings

    get_settings.cache_clear()


def _alembic():
    from alembic.config import Config

    cfg = Config(str(PASTA_PROGRAMA / "alembic.ini"))
    cfg.attributes["manter_log"] = True
    return cfg


def situacao_das_tabelas() -> str:
    """"vazio", "em dia", "atrasado" (faltam migrações) ou "mais novo" (dados de uma versão mais nova do Pet Agro)."""
    from alembic.script import ScriptDirectory
    from sqlalchemy.engine import make_url

    from app.config import get_settings

    url = make_url(get_settings().database_url)
    with conectar(url.username or "", url.password or "", url.port or PORTA_BANCO, BANCO) as conexao, conexao.cursor() as c:
        if not c.execute("SHOW TABLES"):
            return "vazio"
        if not c.execute("SHOW TABLES LIKE 'alembic_version'") or not c.execute("SELECT version_num FROM alembic_version"):
            raise ErroPam("O banco do Pet Agro está incompleto. Restaure um backup pelo Pet Agro - Suporte.")
        atual = str(c.fetchone()[0])
    scripts = ScriptDirectory.from_config(_alembic())
    if atual in scripts.get_heads():
        return "em dia"
    return "atrasado" if atual in {r.revision for r in scripts.walk_revisions()} else "mais novo"


DADOS_MAIS_NOVOS = (
    "Os dados desta loja são de uma versão mais nova do Pet Agro. Instale a versão mais nova, ou restaure um backup antigo "
    "pelo Pet Agro - Suporte."
)


class DadosMaisNovos(ErroPam):
    """Versão antiga do Pet Agro sobre dados de uma mais nova."""


def migrar() -> None:
    """Deixa as tabelas na versão deste programa. Se falhar, o banco volta a ser exatamente o de antes."""
    from alembic import command

    from app.servicos import backup

    backup.resolver_pendencia()
    if PRIMEIRA_VEZ.exists():  # a primeira criação das tabelas foi interrompida: não há dados, recomeça
        from sqlalchemy.engine import make_url

        from app.config import get_settings

        url = make_url(get_settings().database_url)
        with conectar(url.username or "", url.password or "", url.port or PORTA_BANCO) as c, c.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS `{BANCO}`")
            cur.execute(f"CREATE DATABASE `{BANCO}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
    situacao = situacao_das_tabelas()
    log.info("Tabelas: %s", situacao)
    if situacao == "mais novo":
        raise DadosMaisNovos(DADOS_MAIS_NOVOS)
    if situacao == "vazio":
        gravar(PRIMEIRA_VEZ, "")
        command.upgrade(_alembic(), "head")
        PRIMEIRA_VEZ.unlink(missing_ok=True)
    elif situacao == "atrasado":
        copia = backup.criar("antes-de-atualizar")
        with backup.protegido_por(copia):
            command.upgrade(_alembic(), "head")
            if situacao_das_tabelas() != "em dia":
                raise ErroPam("A atualização das tabelas não terminou.")


def preparar(motor: Motor, *, proteger: bool = True) -> None:
    """Deixa tudo pronto para o Pet Agro abrir. Quem chama já tem a Trava."""
    conferir_programa()
    PASTA.mkdir(parents=True, exist_ok=True)
    PASTA_LOGS.mkdir(parents=True, exist_ok=True)
    if proteger:
        _proteger_pasta()
    criou = _criar_pasta_de_dados()
    porta = porta_configurada()
    if not motor.ligado():
        porta = porta_livre(porta or PORTA_BANCO)
    elif porta is None:
        motor.parar()
        porta = porta_livre(PORTA_BANCO)
    log.info("Banco %s, porta %s", "novo" if criou else "existente", porta)
    _escrever_ini(porta)
    motor.instalar()
    motor.iniciar()
    esperar_banco(porta)
    _usuario_do_pam(_senha_do_root(motor, porta), porta)
    migrar()


def diagnostico() -> list[str]:
    """Para o suporte por telefone: o que está certo e o que não está, sem senhas."""
    from app.caminhos import VERSAO

    livre = shutil.disk_usage(PASTA_DADOS).free // 1024**3
    linhas = [f"Versão do Pet Agro: {VERSAO}", f"Dados: {PASTA_DADOS}", f"Espaço livre: {livre} GB"]
    linhas.append(f"Serviço do banco: {'ligado' if Servico().ligado() else 'DESLIGADO'}")
    linhas.append(f"Configuração (.env): {'ok' if ENV.exists() else 'FALTANDO'}")
    if not ENV.exists():
        return linhas
    try:
        linhas.append(f"Tabelas: {situacao_das_tabelas()}")
    except Exception as e:  # noqa: BLE001 — é um diagnóstico: mostra qualquer erro
        linhas.append(f"Tabelas: ERRO {type(e).__name__}: {e}")
    return linhas


def limpar_variaveis() -> None:
    """MYSQL_HOME e parecidas, de outro MySQL no computador, não podem desviar o nosso."""
    for nome in [n for n in os.environ if n.upper().startswith(("MYSQL", "LIBMYSQL"))]:
        os.environ.pop(nome, None)
