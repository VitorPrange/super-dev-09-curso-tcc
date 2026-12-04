"""Cria uma conta ou troca a senha de uma conta, pelo terminal.

O caminho normal é a tela: "Criar conta" e "Esqueci minha senha" no Entrar. Este script é para quem cuida do
servidor (ex.: o e-mail de recuperação não chega porque o SMTP não está configurado).

Uso (na pasta back-end, com o .venv ativo):
    python -m scripts.criar_usuario
"""

import sys
from getpass import getpass

from sqlalchemy import or_, select

from app.database import SessionLocal
from app.models import Usuario
from app.seguranca import agora_utc, gerar_hash


def main() -> int:
    with SessionLocal() as db:
        login = input("Usuário (ou e-mail) da conta: ").strip()
        if not login:
            print("Vazio. Nada foi gravado.")
            return 1
        existente = db.scalar(select(Usuario).where(or_(Usuario.usuario == login, Usuario.email == login.lower())))
        if existente:
            print(f"A conta '{existente.usuario}' já existe. Só a senha será trocada.")
        else:
            print("Conta nova.")
            nome = input("Nome (aparece na tela): ").strip()
            email = input("E-mail (para entrar e recuperar a senha): ").strip().lower()
            if "@" in login or len(login) < 3 or not email:
                print("Use um usuário de pelo menos 3 caracteres (sem @) e informe o e-mail.")
                return 1

        senha = getpass("Senha (mín. 8 caracteres): ")
        if len(senha) < 8 or senha != getpass("Repita a senha: "):
            print("Senha curta ou as duas não conferem. Nada foi gravado.")
            return 1

        if existente:
            existente.senha_hash = gerar_hash(senha)
            existente.senha_alterada_em = agora_utc()
        else:
            db.add(Usuario(usuario=login, nome=nome, email=email, senha_hash=gerar_hash(senha)))
        db.commit()
    print("Pronto.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
