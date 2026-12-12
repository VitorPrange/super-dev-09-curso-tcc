# Receita do PyInstaller: PAMAgro.exe (sem janela) e PAMAgro-Suporte.exe (terminal), com os mesmos arquivos.
# Chamada pelo empacotar.ps1, que define PAM_VERSAO, PAM_TELAS e PAM_ICONE.
import ast
import os
from importlib.util import find_spec
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo,
)

BACK = Path(SPECPATH).parent / "back-end"
VERSAO = os.environ["PAM_VERSAO"]
TELAS = Path(os.environ["PAM_TELAS"])
assert (TELAS / "index.html").exists(), f"Falta o ng build em {TELAS}"

versao_txt = Path(workpath) / "versao.txt"
versao_txt.parent.mkdir(parents=True, exist_ok=True)
versao_txt.write_text(VERSAO, encoding="utf-8")


def ficha(nome, descricao):
    n = (*map(int, VERSAO.split(".")), 0)
    campos = {"CompanyName": "PAM Agro", "FileDescription": descricao, "FileVersion": VERSAO,
              "InternalName": nome, "OriginalFilename": f"{nome}.exe", "ProductName": "PAM Agro", "ProductVersion": VERSAO}
    return VSVersionInfo(
        ffi=FixedFileInfo(filevers=n, prodvers=n, mask=0x3F, flags=0, OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
        kids=[StringFileInfo([StringTable("041604B0", [StringStruct(k, v) for k, v in campos.items()])]),
              VarFileInfo([VarStruct("Translation", [0x0416, 1200])])],
    )


def importados_pelas_migracoes():
    """O que o env.py e as migrações importam. Eles vão como arquivos soltos, e o PyInstaller não olha dentro deles."""
    nomes = set()
    for arquivo in [BACK / "alembic" / "env.py", *(BACK / "alembic" / "versions").glob("*.py")]:
        for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8"))):
            if isinstance(no, ast.Import):
                nomes.update(a.name for a in no.names)
            elif isinstance(no, ast.ImportFrom) and no.module:
                nomes.add(no.module)
                nomes.update(f"{no.module}.{a.name}" for a in no.names)  # pode ser um módulo ou só um nome dele
    return sorted(n for n in nomes if n.split(".")[0] not in ("alembic", "app") and _modulo(n))


def _modulo(nome):
    try:
        return find_spec(nome) is not None
    except ModuleNotFoundError:
        return False


def analisar(entrada):
    return Analysis(
        [str(BACK / "instalado" / entrada)],
        pathex=[str(BACK)],
        # As migrações são lidas do disco pelo Alembic e os modelos por nome: o PyInstaller não os vê sozinho.
        hiddenimports=[*collect_submodules("app", filter=lambda n: True), *collect_submodules("alembic"),
                       *importados_pelas_migracoes(),
                       "scripts.criar_usuario", "pymysql", "sqlalchemy.dialects.mysql.pymysql", "tzdata"],
        datas=[(str(BACK / "alembic"), "alembic"), (str(BACK / "alembic.ini"), "."), (str(BACK / ".env.example"), "."),
               (str(TELAS), "telas"), (str(versao_txt), ".")],
        excludes=["pytest", "tkinter", "PyInstaller", "fastapi_cloud_cli", "IPython"],
    )


def programa(analise, nome, descricao, terminal):
    return EXE(PYZ(analise.pure), analise.scripts, [], exclude_binaries=True, name=nome, console=terminal, upx=False,
               icon=os.environ["PAM_ICONE"], version=ficha(nome, descricao))


pam, suporte = analisar("servidor.py"), analisar("suporte.py")
COLLECT(
    programa(pam, "PAMAgro", "PAM Agro", False), pam.binaries, pam.datas,
    programa(suporte, "PAMAgro-Suporte", "PAM Agro - Suporte", True), suporte.binaries, suporte.datas,
    name="programa", upx=False,
)
