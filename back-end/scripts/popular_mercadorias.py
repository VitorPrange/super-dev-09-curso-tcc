"""Cadastra os produtos da planilha de mercadorias no banco do .env. É o mesmo que o botão em Configurações > Testes.

Só acrescenta: rodar de novo não duplica. Entra tudo ou nada.

Uso (na pasta back-end, com o .venv ativo):
    python -m scripts.popular_mercadorias                       # usa demonstracao/mercadorias.xlsx
    python -m scripts.popular_mercadorias "C:\\outra\\planilha.xlsx"
    python -m scripts.popular_mercadorias --ensaio              # faz tudo e desfaz no fim
"""

import sys
from pathlib import Path

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Usuario
from app.servicos import mercadorias


def main(argumentos: list[str]) -> int:
    caminhos = [a for a in argumentos if not a.startswith("--")]
    arquivo = Path(caminhos[0]) if caminhos else mercadorias.ARQUIVO
    if not arquivo.exists():
        print(f"Não achei {arquivo}.")
        return 1
    with SessionLocal() as db:
        try:
            r = mercadorias.popular(db, arquivo.read_bytes(), db.scalar(select(Usuario)))
        except mercadorias.ErroPlanilha as e:
            print(e)
            return 1
        if "--ensaio" in argumentos:
            db.rollback()
            print("Ensaio: nada foi gravado.")
        else:
            db.commit()
    print(f"{r.criados} produtos cadastrados, {r.ja_existiam} já existiam, {r.ignorados} linhas ignoradas.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
