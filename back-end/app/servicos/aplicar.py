"""Etapa 3 — "Você decide": monta o plano a partir da análise e do rascunho,
e aplica tudo numa transação só (mapa 3.10: tudo ou nada).

O plano é usado duas vezes: para mostrar "Sua seleção" (contadores e
pendências) e para aplicar. Assim a tela e o back nunca discordam."""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Categoria, Configuracao, Nota, Produto, RascunhoNota, Usuario, Vinculo
from app.models.enums import (
    EstadoNota,
    ModoEntradaEstoque,
    OrigemPreco,
    SituacaoParcela,
    TipoHistorico,
    TipoMovimento,
)
from app.servicos import abreviacao, estoque, gtin, historico, restrita
from app.servicos.analise import Analise, CasadoPor, Decisao, ItemAnalisado

ITENS_NOVOS = (Decisao.CADASTRAR, Decisao.VINCULAR, Decisao.NAO_CADASTRAR)
TRES_CASAS = Decimal("0.001")  # estoque guarda até 3 casas


def eh_novo(i: ItemAnalisado) -> bool:
    """Item que o sistema não casou sozinho (3.5): pode ser cadastrado, vinculado ou ignorado."""
    return i.produto is None or i.casado_por is CasadoPor.ESCOLHA


@dataclass
class PlanoItem:
    analisado: ItemAnalisado
    cadastrar: bool = False
    vincular: bool = False  # "Vincular a existente" (N2)
    preco_novo: int | None = None  # preço que será gravado (cadastro ou atualização)
    entrada: Decimal | None = None  # quantidade que entra no estoque
    pendencia: str | None = None

    @property
    def reducao(self) -> bool:
        p = self.analisado.produto
        return (
            not self.cadastrar and p is not None and self.preco_novo is not None and self.preco_novo < p.preco_venda
        )


@dataclass
class Plano:
    analise: Analise
    itens: list[PlanoItem] = field(default_factory=list)

    @property
    def cadastros(self) -> int:
        return sum(1 for p in self.itens if p.cadastrar)

    @property
    def vinculos(self) -> int:
        return sum(1 for p in self.itens if p.vincular)

    @property
    def precos(self) -> int:
        return sum(1 for p in self.itens if p.preco_novo is not None and not p.cadastrar)

    @property
    def reducoes(self) -> int:
        return sum(1 for p in self.itens if p.reducao)

    @property
    def entradas(self) -> int:
        return sum(1 for p in self.itens if p.entrada)

    @property
    def alteracoes(self) -> int:
        """Dec-8: cadastros + vínculos + preços atualizados."""
        return self.cadastros + self.vinculos + self.precos

    @property
    def pendencias(self) -> list[str]:
        return [p.pendencia for p in self.itens if p.pendencia]

    @property
    def pode_aplicar(self) -> bool:
        # PLACEHOLDER (dúvida 29): a nota sem nenhuma mudança de cadastro/preço também
        # pode ser aplicada se tiver entrada de estoque ou parcelas.
        tem_algo = self.alteracoes or self.entradas or any(
            pa.situacao is SituacaoParcela.PREVISTA for pa in self.analise.nota.parcelas
        )
        return not self.pendencias and bool(tem_algo)


def _entrada(i: ItemAnalisado, modo: ModoEntradaEstoque) -> Decimal | None:
    """3.6: automática = qCom × fator; por item = interruptor e quantidade editável; manual = nada."""
    if modo is ModoEntradaEstoque.MANUAL:
        return None
    padrao = i.quantidade_estoque.quantize(TRES_CASAS)
    if modo is ModoEntradaEstoque.AUTOMATICA:
        return padrao
    e = i.escolha.get("estoque") or {}
    if e.get("entrar") is False:
        return None
    q = e.get("quantidade")
    return Decimal(str(q)).quantize(TRES_CASAS) if q is not None else padrao


def montar_plano(a: Analise) -> Plano:
    plano = Plano(analise=a)
    modo = a.config.modo_entrada_estoque
    for i in a.itens:
        p = PlanoItem(analisado=i)
        plano.itens.append(p)
        nome = i.produto.nome if i.produto else i.item.x_prod
        if i.decisao is Decisao.NAO_CADASTRAR:
            continue

        if eh_novo(i) and i.decisao is Decisao.CADASTRAR:
            p.cadastrar = True
            p.preco_novo = i.sugestao.preco_proposto
            if not (i.escolha.get("cadastro") or {}).get("categoria_id"):
                p.pendencia = f"Escolha a categoria de {i.item.x_prod}"
        elif eh_novo(i) and i.decisao is Decisao.VINCULAR:
            if i.produto is None:
                p.pendencia = f"Escolha o produto para vincular {i.item.x_prod}"
                continue
            p.vincular = True
            if i.escolha.get("atualizar_preco"):
                p.preco_novo = _preco_atualizado(i)
        elif i.produto is not None and i.decisao is Decisao.ATUALIZAR:
            p.preco_novo = _preco_atualizado(i)

        if p.reducao and not i.escolha.get("reducao_confirmada"):
            p.pendencia = f"Confirme a redução de preço de {nome}"
        if p.cadastrar or i.produto is not None:
            p.entrada = _entrada(i, modo)
    return plano


def _preco_atualizado(i: ItemAnalisado) -> int | None:
    proposto = i.sugestao.preco_proposto
    if proposto is None or i.produto is None or proposto == i.produto.preco_venda:
        return None
    return proposto


class NaoPodeAplicar(Exception):
    def __init__(self, mensagem: str, pendencias: list[str] | None = None):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.pendencias = pendencias or []


def _codigo_barras_livre(db: Session, codigo: str | None) -> str | None:
    if not codigo:
        return None
    if db.scalar(select(Produto.id).where(Produto.codigo_barras == codigo)) is not None:
        return None
    return codigo


def _cadastrar(db: Session, p: PlanoItem, nota: Nota, config: Configuracao, usuario: Usuario) -> Produto:
    i = p.analisado
    c: dict[str, Any] = i.escolha.get("cadastro") or {}
    categoria = db.get(Categoria, int(c["categoria_id"]))
    if categoria is None:
        raise NaoPodeAplicar(f"A categoria escolhida para {i.item.x_prod} não existe mais")
    # N2: com fator 1 vale o cEAN; com outro fator, só o código da unidade tirado da nota (gtin.py),
    # porque o cEAN aí é o da caixa.
    codigo = c.get("codigo_barras") or (i.item.c_ean if i.fator == 1 else gtin.codigo_da_unidade(i.item))
    if c.get("codigo_barras") and _codigo_barras_livre(db, codigo) is None:
        raise NaoPodeAplicar(f"O código de barras {codigo} já é de outro produto ({i.item.x_prod})")
    produto = Produto(
        nome=(c.get("nome") or i.item.x_prod).upper()[:120],
        categoria_id=categoria.id,
        unidade_venda=(c.get("unidade_venda") or (i.item.u_com if i.fator == 1 else "UN"))[:6].upper(),
        preco_venda=p.preco_novo or 0,
        ultimo_custo=i.custo,
        estoque_atual=Decimal("0"),
        estoque_minimo=Decimal(str(c["estoque_minimo"])) if c.get("estoque_minimo") is not None else config.estoque_minimo_padrao,
        codigo_barras=_codigo_barras_livre(db, codigo),
        ncm=i.item.ncm,
        ativo=True,
    )
    db.add(produto)
    db.flush()
    db.refresh(produto, ["categoria", "preco_travado", "margem_individual"])
    _salvar_vinculo(db, nota, i, produto)
    if c.get("nome"):  # nome escolhido no cadastro rápido: aprende as abreviações do nome da nota
        abreviacao.aprender(db, i.item.x_prod, produto.nome)
    marca = i.escolha.get("restrita_marca") or "AUTO"
    restrita.aplicar_marca(db, produto, restrita.MarcaRestrita(marca))
    historico.mudar_preco(
        db, produto, produto.preco_venda, OrigemPreco.NOTA, usuario, custo=i.custo,
        margem_usada=i.sugestao.margem_usada, margem_percentual=i.sugestao.margem_percentual,
        nota_id=nota.id, cadastro=True,
    )
    historico.registrar(
        db, TipoHistorico.CADASTRO_PRODUTO, f"Produto cadastrado pela nota: {produto.nome}", usuario,
        entidade="produto", entidade_id=produto.id,
        depois={"preco_venda": produto.preco_venda, "nota_id": nota.id},
    )
    return produto


def _salvar_vinculo(db: Session, nota: Nota, i: ItemAnalisado, produto: Produto) -> None:
    """3.5: a próxima nota do mesmo fornecedor com o mesmo cProd é reconhecida sozinha."""
    if nota.fornecedor_id is None:
        return
    v = i.vinculo or db.scalar(
        select(Vinculo).where(Vinculo.fornecedor_id == nota.fornecedor_id, Vinculo.codigo_fornecedor == i.item.c_prod)
    )
    if v is None:
        v = Vinculo(fornecedor_id=nota.fornecedor_id, codigo_fornecedor=i.item.c_prod)
        db.add(v)
    v.produto_id = produto.id
    v.fator_conversao = i.fator
    v.ultimo_custo = i.custo


def aplicar(db: Session, plano: Plano, usuario: Usuario) -> dict[str, Any]:
    """Grava tudo sem commit; quem chama faz commit ou rollback (uma transação)."""
    if plano.pendencias:
        raise NaoPodeAplicar("Ainda há itens para resolver", plano.pendencias)
    if not plano.pode_aplicar:
        raise NaoPodeAplicar("Nada selecionado para aplicar")

    a = plano.analise
    nota, config = a.nota, a.config
    resumo: dict[str, Any] = {"itens": {}}

    for p in plano.itens:
        i = p.analisado
        registro: dict[str, Any] = {"decisao": i.decisao.value if i.decisao else None}
        resumo["itens"][str(i.item.id)] = registro
        if p.cadastrar:
            produto = _cadastrar(db, p, nota, config, usuario)
            registro |= {"produto_id": produto.id, "preco_antes": None, "preco_depois": produto.preco_venda}
        elif i.produto is not None and i.decisao is not Decisao.NAO_CADASTRAR:
            produto = i.produto
            registro |= {"produto_id": produto.id, "preco_antes": produto.preco_venda, "preco_depois": produto.preco_venda}
            produto.ultimo_custo = i.custo
            _salvar_vinculo(db, nota, i, produto)
            if p.preco_novo is not None:
                historico.mudar_preco(
                    db, produto, p.preco_novo, OrigemPreco.NOTA, usuario, custo=i.custo,
                    margem_usada=None if i.escolha.get("preco_manual") else i.sugestao.margem_usada,
                    margem_percentual=None if i.escolha.get("preco_manual") else i.sugestao.margem_percentual,
                    nota_id=nota.id,
                )
                registro["preco_depois"] = p.preco_novo
                historico.registrar(
                    db, TipoHistorico.ALTERACAO_PRECO, f"Preço de {produto.nome} alterado pela nota", usuario,
                    entidade="produto", entidade_id=produto.id,
                    antes={"preco_venda": registro["preco_antes"]}, depois={"preco_venda": p.preco_novo},
                )
        else:
            continue

        i.item.produto_id = produto.id  # o item da nota aponta para o produto (N4)
        if p.entrada:
            estoque.movimentar(
                db, produto, TipoMovimento.ENTRADA_NOTA, p.entrada, usuario,
                motivo="Entrada por nota", nota_id=nota.id,
            )
            registro["entrada"] = float(p.entrada)

    for pa in nota.parcelas:
        if pa.situacao is SituacaoParcela.PREVISTA:
            pa.situacao = SituacaoParcela.ABERTA

    nota.estado = EstadoNota.APLICADA
    nota.aberta_em = nota.aberta_em or datetime.now()
    nota.decidida_em = datetime.now()
    nota.decidida_por_id = usuario.id
    contagem = {
        "cadastros": plano.cadastros, "vinculos": plano.vinculos, "precos": plano.precos,
        "reducoes": plano.reducoes, "entradas": plano.entradas,
    }
    resumo["contagem"] = contagem
    historico.registrar(
        db, TipoHistorico.NOTA_APLICADA, f"{historico.nome_nota(nota)} aplicada", usuario,
        entidade="nota", entidade_id=nota.id, depois=contagem,
    )

    r = db.get(RascunhoNota, nota.id)
    if r is None:
        r = RascunhoNota(nota_id=nota.id, escolhas={})
        db.add(r)
    r.escolhas = {**(r.escolhas or {}), "aplicado": resumo}  # o que foi feito, para o detalhe (N4)
    r.salvo_em = datetime.now()
    db.flush()
    return resumo


def rejeitar(db: Session, nota: Nota, usuario: Usuario) -> None:
    """N7: nenhum cadastro, preço ou estoque muda; parcelas canceladas."""
    for pa in nota.parcelas:
        if pa.situacao is SituacaoParcela.PREVISTA:
            pa.situacao = SituacaoParcela.CANCELADA
    nota.estado = EstadoNota.REJEITADA
    nota.aberta_em = nota.aberta_em or datetime.now()
    nota.decidida_em = datetime.now()
    nota.decidida_por_id = usuario.id
    historico.registrar(
        db, TipoHistorico.NOTA_REJEITADA, f"{historico.nome_nota(nota)} rejeitada", usuario,
        entidade="nota", entidade_id=nota.id,
    )
