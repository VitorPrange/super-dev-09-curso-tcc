"""Onde o Pet Agro guarda cada coisa.

Em desenvolvimento, tudo fica em back-end/, como sempre. Instalado (programa gerado pelo PyInstaller), o programa
fica em "Program Files", que é trocado a cada atualização, e os dados em "ProgramData", que nunca é apagado."""

import os
import sys
from pathlib import Path

INSTALADO = bool(getattr(sys, "frozen", False))

# Arquivos que vêm com o programa: alembic/, alembic.ini, telas/ e versao.txt.
PASTA_PROGRAMA = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


def _pasta_dados() -> Path:
    if pasta := os.environ.get("PAM_DADOS"):  # testes do instalador
        return Path(pasta)
    if INSTALADO:
        return Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "PAM Agro"
    return PASTA_PROGRAMA


PASTA_DADOS = _pasta_dados()  # .env, secrets/, emails/, backups/, logs/
PASTA_TELAS = PASTA_PROGRAMA / "telas"  # resultado do `ng build`; só existe no programa instalado


def _versao() -> str:
    arquivo = PASTA_PROGRAMA / "versao.txt"
    return arquivo.read_text(encoding="utf-8").strip() if arquivo.exists() else "desenvolvimento"


VERSAO = _versao()
