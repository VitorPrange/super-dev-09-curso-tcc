"""Cria (ou troca a senha do) usuário único da loja, pelo terminal.

O caminho normal é a tela: sem usuário, o PAM abre o cadastro (/cadastro); esqueceu a senha, usa o
código de recuperação (/recuperar-senha). Este script é a saída de emergência para quem tem acesso ao
servidor (perdeu a senha E o código). Ele também gera um código de recuperação novo.

Uso (na pasta back-end, com o .venv ativo):
    python -m scripts.criar_usuario
"""

import sys
from getpass import getpass

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Usuario
from app.seguranca import gerar_codigo_recuperacao, gerar_hash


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

        codigo = gerar_codigo_recuperacao()
        if existente:
            existente.senha_hash = gerar_hash(senha)
            existente.codigo_recuperacao_hash = gerar_hash(codigo)
        else:
            db.add(Usuario(usuario=nome_usuario, nome=nome, senha_hash=gerar_hash(senha),
                           codigo_recuperacao_hash=gerar_hash(codigo)))
        db.commit()
    print(f"Pronto. Código de recuperação (anote; ele não aparece de novo): {codigo}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
