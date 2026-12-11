"""Etapa 2 — "Entenda os itens da nota": casa cada item com o catálogo (3.5),
calcula custo e preço (3.1–3.4) e marca venda restrita (C8). Lê o rascunho
(escolhas ainda não aplicadas) para refletir preço manual, "terminar em",
vínculo, cadastro e fator. Não grava nada."""

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Configuracao, ItemNota, Nota, Produto, RascunhoNota, Vinculo
from app.models.enums import MargemUsada
from app.servicos import preco as motor
from app.servicos import gtin, parecido, restrita


class CasadoPor(StrEnum):
    VINCULO = "VINCULO"  # fornecedor + cProd
    EAN = "EAN"  # cEAN (ou o código da unidade tirado da nota) = código de barras do produto
    ESCOLHA = "ESCOLHA"  # "Vincular a existente" no rascunho


class Decisao(StrEnum):
    """Etapa 3. Item novo: CADASTRAR, VINCULAR ou NAO_CADASTRAR.
    Item existente com preço proposto: ATUALIZAR ou MANTER."""

    CADASTRAR = "CADASTRAR"
    VINCULAR = "VINCULAR"
    NAO_CADASTRAR = "NAO_CADASTRAR"
    ATUALIZAR = "ATUALIZAR"
    MANTER = "MANTER"


@dataclass
class ItemAnalisado:
    item: ItemNota
    produto: Produto | None
    casado_por: CasadoPor | None
    vinculo: Vinculo | None
    fator: Decimal
    custo: Decimal
    sugestao: motor.Sugestao
    restrita: bool
    restrita_motivo: str | None
    escolha: dict[str, Any]
    decisao: Decisao | None
    parecidos: list[tuple[int, str]] = field(default_factory=list)  # só em item novo

    @property
    def quantidade_estoque(self) -> Decimal:
        """3.6: qCom × fator."""
        return self.item.q_com * self.fator


@dataclass
class Analise:
    nota: Nota
    config: Configuracao
    itens: list[ItemAnalisado] = field(default_factory=list)

    @property
    def visiveis(self) -> list[ItemAnalisado]:
        return [i for i in self.itens if not i.restrita]

    @property
    def ocultos(self) -> list[ItemAnalisado]:
        return [i for i in self.itens if i.restrita]


def escolhas_da_nota(db: Session, nota_id: int) -> dict[str, Any]:
    r = db.get(RascunhoNota, nota_id)
    return dict(r.escolhas) if r and r.escolhas else {}


def casar(db: Session, fornecedor_id: int | None, item: ItemNota) -> tuple[Produto | None, CasadoPor | None, Vinculo | None]:
    """3.5: vínculo salvo (fornecedor + cProd), depois código de barras (o da nota e, se for
    caixa ou display, o da unidade avulsa: servicos/gtin.py). Nunca pelo nome."""
    if fornecedor_id is not None:
        v = db.scalar(
            select(Vinculo).where(Vinculo.fornecedor_id == fornecedor_id, Vinculo.codigo_fornecedor == item.c_prod)
        )
        if v is not None:
            return db.get(Produto, v.produto_id), CasadoPor.VINCULO, v
    if item.c_ean:
        p = db.scalar(select(Produto).where(Produto.codigo_barras == item.c_ean))
        if p is not None:
            return p, CasadoPor.EAN, None
    unidade = gtin.codigo_da_unidade(item)
    if unidade:
        p = db.scalar(select(Produto).where(Produto.codigo_barras == unidade))
        if p is not None:
            return p, CasadoPor.EAN, None
    return None, None, None


def _fator_padrao(item: ItemNota, produto: Produto | None) -> Decimal:
    """Sem vínculo nem escolha: qTrib ÷ qCom quando a nota diz quantas unidades vêm na embalagem.
    Se o produto casou pelo próprio cEAN, a unidade da nota já é a vendida (fator 1)."""
    if produto is not None and item.c_ean and produto.codigo_barras == item.c_ean:
        return Decimal("1")
    return gtin.fator_da_nota(item) or Decimal("1")


def decisao_padrao(estado: motor.EstadoItem) -> Decisao | None:
    """Proposta inicial da etapa 3: cadastrar novos e atualizar aumentos.
    Reduções começam em MANTER porque exigem confirmação (Dec-11)."""
    if estado is motor.EstadoItem.NOVO:
        return Decisao.CADASTRAR
    if estado is motor.EstadoItem.AUMENTO:
        return Decisao.ATUALIZAR
    if estado is motor.EstadoItem.REDUCAO:
        return Decisao.MANTER
    return None


def _decimal(v: Any) -> Decimal | None:
    return None if v is None else Decimal(str(v))


def analisar(db: Session, nota: Nota) -> Analise:
    config = db.get(Configuracao, 1)
    assert config is not None
    regras = restrita.carregar_regras(db)
    escolhas = escolhas_da_nota(db, nota.id).get("itens", {})
    analise = Analise(nota=nota, config=config)
    catalogo: parecido.Catalogo | None = None

    for item in nota.itens:
        e: dict[str, Any] = escolhas.get(str(item.id), {})
        decisao = Decisao(e["decisao"]) if e.get("decisao") else None

        produto, por, vinculo = casar(db, nota.fornecedor_id, item)
        if decisao is Decisao.VINCULAR and e.get("vincular_produto_id"):
            escolhido = db.get(Produto, int(e["vincular_produto_id"]))
            if escolhido is not None:
                produto, por, vinculo = escolhido, CasadoPor.ESCOLHA, None
        elif decisao in (Decisao.CADASTRAR, Decisao.NAO_CADASTRAR) and por is None:
            produto = None

        fator = _decimal(e.get("fator")) or (vinculo.fator_conversao if vinculo else _fator_padrao(item, produto))
        # Custo digitado na revisão (por unidade de venda) vence o da nota.
        custo = _decimal(e.get("custo_manual")) or motor.custo_unitario(item.v_un_com, fator)

        sug = motor.decidir(
            custo=custo,
            preco_atual=produto.preco_venda if produto else None,
            travado=bool(produto and produto.preco_travado),
            margem_individual=produto.margem_individual.percentual if produto and produto.margem_individual else None,
            margem_nota=nota.margem_nota,
            margem_global=config.margem_global,
            arredondar_ligado=config.arredondar_precos,
            preco_manual=e.get("preco_manual"),
            final=e.get("final"),
        )

        if produto is not None:
            marca, motivo = produto.restrita, produto.restrita_motivo
        elif e.get("restrita_marca") in ("RESTRITO", "NAO_RESTRITO"):
            marca = e["restrita_marca"] == "RESTRITO"
            motivo = "Marcado manualmente"
        else:
            cadastro = e.get("cadastro") or {}
            r = restrita.avaliar(
                restrita.Dados(
                    ncm=item.ncm,
                    categoria_id=cadastro.get("categoria_id"),
                    codigos={
                        c for c in (item.c_ean, gtin.codigo_da_unidade(item), item.c_prod, cadastro.get("codigo_barras")) if c
                    },
                    descricao=item.x_prod,
                    fornecedor_ids={nota.fornecedor_id} if nota.fornecedor_id else set(),
                ),
                regras,
            )
            marca, motivo = r.restrita, r.motivo

        parecidos: list[tuple[int, str]] = []
        if produto is None:
            catalogo = catalogo or parecido.Catalogo(db)
            parecidos = [
                (pid, nome) for pid, nome in catalogo.parecidos(item.x_prod, (e.get("cadastro") or {}).get("nome"))
                if restrita.pode_ver(db, db.get(Produto, pid))
            ]

        analise.itens.append(
            ItemAnalisado(
                item=item, produto=produto, casado_por=por, vinculo=vinculo, fator=fator, custo=custo,
                sugestao=sug, restrita=marca, restrita_motivo=motivo, escolha=e,
                decisao=decisao or decisao_padrao(sug.estado), parecidos=parecidos,
            )
        )
    return analise


def carregar_nota(db: Session, nota_id: int) -> Nota | None:
    return db.scalar(
        select(Nota).where(Nota.id == nota_id).options(selectinload(Nota.itens), selectinload(Nota.parcelas))
    )


MARGEM_ROTULO = {MargemUsada.INDIVIDUAL: "individual", MargemUsada.NOTA: "desta nota", MargemUsada.GLOBAL: "global"}
