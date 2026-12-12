"""O preparo do banco da loja, com um MySQL de verdade numa pasta provisória (sem serviço do Windows nem administrador).

Cada teste provoca uma falha que pode acontecer na loja. Pulado se a máquina não tiver os programas do MySQL 8.4."""

import os
import shutil
import socket
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

BIN = Path(os.environ.get("PAM_MYSQL", r"C:\Program Files\MySQL\MySQL Server 8.4"))
pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or not (BIN / "bin" / "mysqld.exe").exists(), reason="sem o MySQL 8.4 nesta máquina"
)

from app import caminhos  # noqa: E402
from app.servicos import backup  # noqa: E402

if sys.platform == "win32":
    from instalado import banco, comum


class Processo:
    """Um MySQL comum no lugar do serviço."""

    def __init__(self) -> None:
        self.p: subprocess.Popen | None = None

    def instalar(self) -> None: ...

    def ligado(self) -> bool:
        return self.p is not None and self.p.poll() is None

    def iniciar(self) -> None:
        if not self.ligado():
            self.p = subprocess.Popen(
                [str(banco.mysql() / "bin" / "mysqld.exe"), f"--defaults-file={banco.MY_INI}", "--no-monitor"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=comum.SEM_JANELA,
            )

    def parar(self) -> None:  # como uma queda de energia: sem aviso
        if self.p and self.ligado():
            self.p.kill()
            self.p.wait()


@pytest.fixture(scope="module")
def modelo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Uma pasta de dados recém-criada: cada teste parte de uma cópia (criar do zero leva ~10 s)."""
    return tmp_path_factory.mktemp("modelo") / "banco"


@pytest.fixture
def loja(tmp_path: Path, modelo: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Processo]:
    from app.config import Settings, get_settings

    dados = tmp_path / "Dados da Loja"
    mysql = dados / "mysql"
    for nome, valor in {
        "PASTA": mysql, "MY_INI": mysql / "my.ini", "DADOS": mysql / "banco", "SENHA_ROOT": mysql / "root.txt",
        "PRIMEIRA_VEZ": mysql / "criando-tabelas.txt", "ENV": dados / ".env", "PASTA_LOGS": dados / "logs",
        "PORTA_BANCO": 3390, "mysql": lambda: BIN,
    }.items():
        monkeypatch.setattr(banco, nome, valor)
    monkeypatch.setattr(backup, "PASTA", dados / "backups")
    monkeypatch.setattr(backup, "pasta_mysql", lambda: BIN / "bin")
    monkeypatch.setitem(Settings.model_config, "env_file", dados / ".env")
    for variavel in ("DATABASE_URL", "JWT_SECRET"):
        monkeypatch.delenv(variavel, raising=False)
    if modelo.exists():
        mysql.mkdir(parents=True)
        shutil.copytree(modelo, mysql / "banco")
    motor = Processo()
    get_settings.cache_clear()
    yield motor
    motor.parar()
    get_settings.cache_clear()


def preparar(motor: Processo) -> None:
    banco.preparar(motor, proteger=False)


def sql(comando: str, *, ler: bool = False):
    from sqlalchemy.engine import make_url

    from app.config import get_settings

    url = make_url(get_settings().database_url)
    with banco.conectar(url.username, url.password, url.port, "pam_agro") as c, c.cursor() as cur:
        cur.execute(comando)
        return cur.fetchone()[0] if ler else None


def marcar() -> None:
    sql("INSERT INTO categoria (nome, ativa) VALUES ('DADO DA LOJA', 1)")


def dados_ok() -> bool:
    return sql("SELECT COUNT(*) FROM categoria WHERE nome = 'DADO DA LOJA'", ler=True) == 1


def test_do_zero_e_rodar_de_novo(loja: Processo, modelo: Path, monkeypatch: pytest.MonkeyPatch):
    if not modelo.exists():  # a criação de verdade, uma vez
        banco.PASTA.mkdir(parents=True)
        (banco.PASTA / "banco.novo").mkdir()  # resto de uma instalação interrompida
        (banco.PASTA / "banco.novo" / "lixo").touch()
        banco.PASTA_LOGS.mkdir(parents=True)
        assert banco._criar_pasta_de_dados() is True
        shutil.copytree(banco.DADOS, modelo)
    preparar(loja)
    assert banco.situacao_das_tabelas() == "em dia"
    assert not banco.PRIMEIRA_VEZ.exists()
    marcar()
    env, root = banco.ENV.read_text(encoding="utf-8"), banco.SENHA_ROOT.read_text(encoding="utf-8")
    assert "JWT_SECRET=\n" not in env and "TROQUE" not in env and "SENHA@" not in env
    preparar(loja)
    assert dados_ok()
    assert banco.ENV.read_text(encoding="utf-8") == env and banco.SENHA_ROOT.read_text(encoding="utf-8") == root
    for usuario in ("root", "pam_agro"):
        assert not banco._entra(usuario, "", banco.porta_configurada())


def test_queda_de_energia_e_arquivos_perdidos(loja: Processo):
    preparar(loja)
    marcar()
    loja.parar()
    banco.ENV.write_text(banco.ENV.read_text(encoding="utf-8") + "SMTP_HOST=smtp.da.loja\n", encoding="utf-8")
    banco.SENHA_ROOT.unlink()
    banco.MY_INI.unlink()
    preparar(loja)
    assert dados_ok()
    assert "SMTP_HOST=smtp.da.loja" in banco.ENV.read_text(encoding="utf-8")
    banco.ENV.unlink()
    preparar(loja)
    assert dados_ok()


def test_porta_do_banco_ocupada_por_outro_programa(loja: Processo):
    preparar(loja)
    marcar()
    antiga = banco.porta_configurada()
    loja.parar()
    with socket.socket() as outro:
        outro.bind(("127.0.0.1", antiga))
        outro.listen()
        preparar(loja)
        assert banco.porta_configurada() != antiga
        assert dados_ok()


def test_pasta_estragada_nunca_vira_banco_vazio(loja: Processo):
    preparar(loja)
    loja.parar()
    (banco.DADOS / "mysql.ibd").rename(banco.DADOS / "sumiu")
    with pytest.raises(comum.ErroPam, match="não mexeu"):
        preparar(loja)
    assert (banco.DADOS / "pam_agro").exists()


def test_primeira_criacao_interrompida_recomeca(loja: Processo):
    preparar(loja)
    sql("UPDATE alembic_version SET version_num = '8f7c93641ae9'")
    banco.PRIMEIRA_VEZ.touch()  # a marca que a queda de energia deixaria
    preparar(loja)
    assert banco.situacao_das_tabelas() == "em dia" and not banco.PRIMEIRA_VEZ.exists()


def test_dados_de_versao_mais_nova_sao_recusados(loja: Processo):
    preparar(loja)
    marcar()
    sql("UPDATE alembic_version SET version_num = 'ffffffffffff'")
    with pytest.raises(comum.ErroPam, match="mais nova"):
        preparar(loja)
    assert dados_ok()


def _atrasar() -> None:
    """Volta uma migração, como numa loja com a versão anterior."""
    from alembic import command

    command.downgrade(banco._alembic(), "-1")


def test_atualizacao_faz_backup_e_migra(loja: Processo):
    preparar(loja)
    marcar()
    _atrasar()
    assert banco.situacao_das_tabelas() == "atrasado"
    preparar(loja)
    assert banco.situacao_das_tabelas() == "em dia" and dados_ok()
    assert [a for a in backup.listar() if "antes-de-atualizar" in a.name]


def test_migracao_que_quebra_no_meio_devolve_o_banco_de_antes(loja: Processo, monkeypatch: pytest.MonkeyPatch):
    from alembic import command

    preparar(loja)
    marcar()
    _atrasar()
    antes = sql("SELECT version_num FROM alembic_version", ler=True)

    def quebrar(*_):
        sql("DROP TABLE abreviacao")  # o MySQL não desfaz DDL: só o backup salva
        sql("UPDATE categoria SET nome = 'ESTRAGADO'")
        raise RuntimeError("migração com defeito")

    with monkeypatch.context() as m:
        m.setattr(command, "upgrade", quebrar)
        with pytest.raises(RuntimeError):
            preparar(loja)
    assert dados_ok() and sql("SELECT COUNT(*) FROM abreviacao", ler=True) is not None
    assert sql("SELECT version_num FROM alembic_version", ler=True) == antes
    preparar(loja)  # com a correção, atualiza
    assert dados_ok() and banco.situacao_das_tabelas() == "em dia"


def test_sem_backup_nao_migra(loja: Processo, monkeypatch: pytest.MonkeyPatch):
    preparar(loja)
    marcar()
    _atrasar()
    with monkeypatch.context() as m:
        m.setattr(backup, "ESPACO_MINIMO", 1 << 60)
        with pytest.raises(backup.ErroBackup, match="disco"):
            preparar(loja)
    assert banco.situacao_das_tabelas() == "atrasado" and dados_ok()


def test_arquivo_apagado_pelo_antivirus(loja: Processo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(banco, "mysql", lambda: tmp_path)
    with pytest.raises(comum.ErroPam, match="antivírus"):
        preparar(loja)


def test_trava_e_portas(tmp_path: Path):
    a, b = comum.Trava(tmp_path / "t.lock"), comum.Trava(tmp_path / "t.lock")
    assert a.tentar() and not b.tentar()
    a.soltar()
    assert b.esperar(1)
    b.soltar()
    with comum.reservar_porta(18420) as s1, comum.reservar_porta(18420) as s2:
        assert s1.getsockname()[1] != s2.getsockname()[1]
    assert caminhos.INSTALADO is False
