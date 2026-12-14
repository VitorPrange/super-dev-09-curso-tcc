"""Gravação do histórico (H1) e do histórico de preços (P2). Nada aqui dá commit:
quem chama decide, para o registro entrar na mesma transação da mudança."""

import re
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.models import Nota, PrecoHistorico, Produto, RegistroHistorico, Usuario
from app.models.enums import MargemUsada, OrigemPreco, TipoHistorico


def _json(valor: Any) -> Any:
    if isinstance(valor, Decimal):
        return float(valor)
    if hasattr(valor, "isoformat"):
        return valor.isoformat()
    return valor


def nome_nota(nota: Nota) -> str:
    """Como a nota aparece no histórico: "NF-e 1.355.203 · Muller Distribuidora" (número com pontos e fornecedor)."""
    n = (nota.numero or "").strip()
    # Igual à lista de notas: pelo menos 6 dígitos, com ponto a cada 3 (000.118 · 1.355.203).
    numero = re.sub(r"\B(?=(\d{3})+$)", ".", n.zfill(6)) if n.isdigit() else (n or f"nº {nota.id}")
    f = nota.fornecedor
    quem = (f.apelido or f.nome) if f is not None else nota.emitente_nome
    return f"NF-e {numero} · {quem}" if quem else f"NF-e {numero}"


def registrar(
    db: Session,
    tipo: TipoHistorico,
    descricao: str,
    usuario: Usuario | None,
    *,
    entidade: str | None = None,
    entidade_id: int | None = None,
    antes: dict[str, Any] | None = None,
    depois: dict[str, Any] | None = None,
) -> RegistroHistorico:
    registro = RegistroHistorico(
        tipo=tipo,
        descricao=descricao[:300],
        entidade=entidade,
        entidade_id=entidade_id,
        antes={k: _json(v) for k, v in antes.items()} if antes else None,
        depois={k: _json(v) for k, v in depois.items()} if depois else None,
        usuario_id=usuario.id if usuario else None,
    )
    db.add(registro)
    return registro


def mudar_preco(
    db: Session,
    produto: Produto,
    preco_novo: int,
    origem: OrigemPreco,
    usuario: Usuario | None,
    *,
    custo: Decimal | None = None,
    margem_usada: MargemUsada | None = None,
    margem_percentual: Decimal | None = None,
    nota_id: int | None = None,
    cadastro: bool = False,
) -> bool:
    """Troca o preço de venda e grava em preco_historico. Devolve False se não mudou.
    O preço travado acompanha a edição (o cadeado só bloqueia a sugestão)."""
    anterior = None if cadastro else produto.preco_venda
    if not cadastro and anterior == preco_novo:
        return False
    produto.preco_venda = preco_novo
    if produto.preco_travado is not None:
        produto.preco_travado.preco = preco_novo
    db.flush()  # garante produto.id no cadastro
    db.add(
        PrecoHistorico(
            produto_id=produto.id,
            preco_anterior=anterior,
            preco_novo=preco_novo,
            custo=custo,
            margem_usada=margem_usada,
            margem_percentual=margem_percentual,
            origem=origem,
            nota_id=nota_id,
            usuario_id=usuario.id if usuario else None,
        )
    )
    return True
