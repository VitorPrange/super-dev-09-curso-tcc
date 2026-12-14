"""Todos os modelos importados aqui, para o Alembic enxergar as tabelas."""

from app.models.abreviacao import Abreviacao
from app.models.configuracao import Configuracao
from app.models.estoque import MovimentoEstoque
from app.models.historico import PrecoHistorico, RegistroHistorico
from app.models.fornecedor import Fornecedor, Vinculo
from app.models.nota import ItemNota, Nota, Parcela, RascunhoNota
from app.models.restrita import RegraRestrita
from app.models.produto import Categoria, MargemIndividual, PrecoTravado, Produto
from app.models.usuario import TokenSenha, Usuario
from app.models.venda import ItemVenda, Venda
from app.models.financeiro import Lancamento
from app.models.sefaz import EstadoSefaz, EventoNota

__all__ = [
    "Abreviacao",
    "EstadoSefaz",
    "EventoNota",
    "ItemVenda",
    "Venda",
    "Lancamento",
    "RascunhoNota",
    "RegraRestrita",
    "ItemNota",
    "Nota",
    "Parcela",
    "MovimentoEstoque",
    "PrecoHistorico",
    "RegistroHistorico",
    "TokenSenha",
    "Usuario",
    "Categoria",
    "Configuracao",
    "Fornecedor",
    "MargemIndividual",
    "PrecoTravado",
    "Produto",
    "Vinculo",
]
