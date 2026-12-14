"""Backup de verdade, com mysqldump e mysql, no pam_agro_test."""

import gzip
from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from app.config import get_settings
from app.servicos import backup

URL = get_settings().database_url_test


@pytest.fixture(autouse=True)
def pasta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    destino = tmp_path / "pasta com espaço e ação"
    monkeypatch.setattr(backup, "PASTA", destino)
    return destino


@pytest.fixture
def banco(engine_teste: Engine) -> Iterator[Engine]:
    engine_teste.dispose()
    original = backup.criar("manual", URL)
    yield engine_teste
    engine_teste.dispose()
    backup.importar(original, URL)
    engine_teste.dispose()


def _nome(banco: Engine, valor: str | None = None) -> str | None:
    with banco.begin() as c:
        if valor is not None:
            c.execute(text("DELETE FROM categoria WHERE nome LIKE 'BKP%'"))
            c.execute(text("INSERT INTO categoria (nome, ativa) VALUES (:n, 1)"), {"n": valor})
        return c.scalar(text("SELECT nome FROM categoria WHERE nome LIKE 'BKP%'"))


def test_ida_e_volta_com_acentos(banco: Engine):
    _nome(banco, "BKP RAÇÃO É ÓTIMA 🐶")
    arquivo = backup.criar("manual", URL)
    _nome(banco, "BKP ERRADO")
    with banco.begin() as c:
        c.execute(text("CREATE TABLE sobra_de_versao_nova (id INT)"))
    banco.dispose()
    seguranca = backup.restaurar(arquivo, URL)
    assert _nome(banco) == "BKP RAÇÃO É ÓTIMA 🐶"
    with banco.begin() as c:
        assert c.scalar(text("SHOW TABLES LIKE 'sobra_de_versao_nova'")) is None
    assert seguranca is not None and "antes-de-restaurar" in seguranca.name
    assert not list(backup.PASTA.glob("*.parcial")) and not (backup.PASTA / "voltar-para.txt").exists()


def test_backup_cortado_nao_mexe_no_banco(banco: Engine):
    _nome(banco, "BKP ATUAL")
    bom = backup.criar("manual", URL)
    cortado = backup.PASTA / "pam_agro-2020-01-01_000000-manual.sql.gz"
    cortado.write_bytes(bom.read_bytes()[:-500])
    with pytest.raises(backup.ErroBackup, match="danificado"):
        backup.restaurar(cortado, URL)
    sem_fim = gzip.decompress(bom.read_bytes()).split(b"-- Dump completed")[0]
    cortado.write_bytes(gzip.compress(sem_fim))
    with pytest.raises(backup.ErroBackup, match="incompleto"):
        backup.restaurar(cortado, URL)
    cortado.write_bytes(gzip.compress(b"CREATE TABLE outro (id INT);\n-- Dump completed\n"))
    with pytest.raises(backup.ErroBackup, match="não é um backup do Pet Agro"):
        backup.restaurar(cortado, URL)
    assert _nome(banco) == "BKP ATUAL"


def test_falha_no_meio_da_restauracao_volta_ao_que_era(banco: Engine):
    _nome(banco, "BKP ATUAL")
    ruim = backup.PASTA / "pam_agro-2020-01-01_000000-manual.sql.gz"
    ruim.write_bytes(gzip.compress(
        b"CREATE TABLE `alembic_version` (v INT);\nISTO NAO E SQL;\n-- Dump completed on 2020-01-01\n"))
    banco.dispose()
    with pytest.raises(backup.ErroBackup, match="Não consegui restaurar"):
        backup.restaurar(ruim, URL)
    assert _nome(banco) == "BKP ATUAL"


def test_queda_de_energia_no_meio_e_desfeita_ao_ligar(banco: Engine):
    _nome(banco, "BKP BOM")
    bom = backup.criar("antes-de-atualizar", URL)
    (backup.PASTA / "voltar-para.txt").write_text(bom.name, encoding="utf-8")  # a marca que a queda deixaria
    with banco.begin() as c:
        c.execute(text("DROP TABLE abreviacao"))
    banco.dispose()
    assert backup.resolver_pendencia(URL) == bom.name
    assert _nome(banco) == "BKP BOM"
    assert backup.resolver_pendencia(URL) is None


def test_senha_errada_nao_apaga_os_bons(banco: Engine):
    antes = backup.listar()
    ruim = backup.make_url(URL).set(password="errada").render_as_string(hide_password=False)
    with pytest.raises(backup.ErroBackup):
        backup.criar("diario", ruim)
    assert backup.listar() == antes
    assert backup.ultimo_erro
    backup.criar("diario", URL)
    assert backup.ultimo_erro is None


def test_guarda_os_30_ultimos_e_os_de_seguranca_a_parte(pasta: Path):
    pasta.mkdir()
    for dia in range(1, 32):
        (pasta / f"pam_agro-2026-01-{dia:02d}_120000-diario.sql.gz").touch()
        (pasta / f"pam_agro-2025-01-{dia:02d}_120000-antes-de-atualizar.sql.gz").touch()
    (pasta / "voltar-para.txt").write_text("pam_agro-2025-01-01_120000-antes-de-atualizar.sql.gz", encoding="utf-8")
    backup._podar()
    nomes = [a.name for a in backup.listar()]
    assert sum("diario" in n for n in nomes) == 30
    assert "pam_agro-2026-01-01_120000-diario.sql.gz" not in nomes
    assert sum("antes-de" in n for n in nomes) == 11  # 10 e o que está em uso


def test_disco_cheio(pasta: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(backup, "ESPACO_MINIMO", 1 << 60)
    with pytest.raises(backup.ErroBackup, match="disco"):
        backup.criar("diario", URL)


def test_backup_do_dia(pasta: Path):
    import os
    assert backup.falta_o_de_hoje()
    pasta.mkdir()
    arquivo = pasta / "pam_agro-2026-01-01_120000-diario.sql.gz"
    arquivo.touch()
    assert not backup.falta_o_de_hoje()
    for quando in (datetime.now() - timedelta(hours=25), datetime.now() + timedelta(days=400)):
        os.utime(arquivo, (quando.timestamp(),) * 2)
        assert backup.falta_o_de_hoje()
