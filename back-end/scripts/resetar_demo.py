"""Volta o banco ao cenário de demonstração, para ensaiar a apresentação quantas vezes quiser.

Apaga notas, produtos, vendas, financeiro e histórico, devolve a configuração ao padrão e roda o seed_demo.
As contas de usuário ficam (login e senha continuam os mesmos).

Uso (na pasta back-end, com o .venv ativo):
    python -m scripts.resetar_demo
Ou, na pasta do projeto:  .\\resetar-demo.ps1
"""

import sys

from sqlalchemy import inspect, text

from app.database import engine

MANTER = {"usuario", "alembic_version"}

# Mesma linha que a migração base cria.
CONFIG_PADRAO = (
    "INSERT INTO configuracao (id, nome_loja, margem_global, arredondar_precos,"
    " modo_entrada_estoque, permitir_saldo_negativo, pedir_forma_pagamento,"
    " estoque_minimo_padrao, modo_ciencia, dias_lembrete_manifestacao,"
    " mostrar_restritos)"
    " VALUES (1, '', 30.00, FALSE, 'POR_ITEM', FALSE, TRUE, 0, 'MANUAL', 30, TRUE)"
)


def main() -> int:
    with engine.begin() as c:
        if not c.execute(text("SELECT COUNT(*) FROM usuario")).scalar():
            print("Nenhuma conta. Crie uma na tela (Criar conta) ou com: python -m scripts.criar_usuario")
            return 1
        c.execute(text("SET FOREIGN_KEY_CHECKS=0"))
        for tabela in inspect(c).get_table_names():
            if tabela not in MANTER:
                c.execute(text(f"TRUNCATE TABLE `{tabela}`"))
        c.execute(text("SET FOREIGN_KEY_CHECKS=1"))
        c.execute(text(CONFIG_PADRAO))
    print("Dados apagados (contas mantidas). Montando a demonstração…")

    from scripts.seed_demo import main as seed

    return seed(forcar=False)


if __name__ == "__main__":
    sys.exit(main())
