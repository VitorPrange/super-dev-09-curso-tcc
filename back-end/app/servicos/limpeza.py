"""Apaga todos os dados do sistema, menos as contas (usuários e senhas). Quem chama faz o backup antes."""

from sqlalchemy import delete, text, update
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Configuracao, EstadoSefaz

# O certificado é um arquivo fora do banco: a linha dele fica, e só a posição da busca de notas volta ao começo.
MANTER = {"usuario", "estado_sefaz"}


def _tabelas():
    # Na ordem inversa das chaves estrangeiras: primeiro quem aponta, depois quem é apontado.
    return [t for t in reversed(Base.metadata.sorted_tables) if t.name not in MANTER]


def limpar(db: Session) -> None:
    """Sem commit. Usa DELETE, e não TRUNCATE, porque o TRUNCATE do MySQL não volta atrás se algo falhar no meio."""
    for tabela in _tabelas():
        db.execute(delete(tabela))
    db.execute(update(EstadoSefaz).values(ult_nsu="0" * 15, max_nsu=None, ultimos_documentos=0))
    db.expire_all()
    db.add(Configuracao(id=1))  # a linha única, com os valores de fábrica
    db.flush()


def zerar_numeracao(db: Session) -> None:
    """A próxima venda volta a ser a nº 1. Só depois do commit: ALTER TABLE confirma sozinho o que estiver aberto."""
    for tabela in _tabelas():
        if tabela.autoincrement_column is not None:
            db.execute(text(f"ALTER TABLE `{tabela.name}` AUTO_INCREMENT = 1"))
