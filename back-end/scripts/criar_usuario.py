"""Cria (ou troca a senha do) usuário único da loja. Não há cadastro pela tela (D13).

Uso (na pasta back-end, com o .venv ativo):
    python -m scripts.criar_usuario
"""

import sys
from getpass import getpass

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Usuario
from app.seguranca import gerar_hash


def main() -> int:
    with SessionLocal() as db:
        existente = db.scalar(select(Usuario))
        if existente:
            print(f"Já existe o usuário '{existente.usuario}'. Só a senha será trocada.")
        else:
            nome_usuario = input("Usuário para entrar: ").strip()
            nome = input("Nome (aparece na tela): ").strip()
            if not nome_usuario:
                print("Usuário vazio.")
                return 1

        senha = getpass("Senha (mín. 8 caracteres): ")
        if len(senha) < 8 or senha != getpass("Repita a senha: "):
            print("Senha curta ou as duas não conferem. Nada foi gravado.")
            return 1

        if existente:
            existente.senha_hash = gerar_hash(senha)
        else:
            db.add(Usuario(usuario=nome_usuario, nome=nome, senha_hash=gerar_hash(senha)))
        db.commit()
    print("Pronto.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
