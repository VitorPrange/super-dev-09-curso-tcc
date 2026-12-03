"""Todos os modelos importados aqui, para o Alembic enxergar as tabelas."""

from app.models.configuracao import Configuracao
from app.models.fornecedor import Fornecedor, Vinculo
from app.models.produto import Categoria, MargemIndividual, PrecoTravado, Produto
from app.models.usuario import Usuario

__all__ = [
    "Usuario",
    "Categoria",
    "Configuracao",
    "Fornecedor",
    "MargemIndividual",
    "PrecoTravado",
    "Produto",
    "Vinculo",
]
