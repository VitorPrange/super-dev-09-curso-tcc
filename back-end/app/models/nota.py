from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Numeric, String, UniqueConstraint, text
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Text

from app.database import MYSQL_TABLE_OPTS, Base
from app.models.enums import (
    ErroNota,
    EstadoNota,
    Manifestacao,
    OrigemNota,
    SituacaoParcela,
)
from app.models.fornecedor import Fornecedor
from app.models.tipos import Centavos, CriadoEm, Percentual, enum_coluna

# MEDIUMTEXT no MySQL (o XML passa dos 64 KB do TEXT); TEXT nos outros bancos.
TextoGrande = Text().with_variant(MEDIUMTEXT(), "mysql")


class Nota(Base):
    """NF-e de entrada. A chave identifica a nota: resumo (SEFAZ) e XML completo
    são a mesma linha. Nota com erro não tem chave (pode haver várias tentativas)."""

    __tablename__ = "nota"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    chave: Mapped[str | None] = mapped_column(String(44), unique=True)
    numero: Mapped[str | None] = mapped_column(String(9))
    serie: Mapped[str | None] = mapped_column(String(3))
    fornecedor_id: Mapped[int | None] = mapped_column(ForeignKey("fornecedor.id"), index=True)
    emitente_documento: Mapped[str | None] = mapped_column(String(14))  # CNPJ ou CPF
    emitente_nome: Mapped[str | None] = mapped_column(String(120))
    destinatario_documento: Mapped[str | None] = mapped_column(String(14))
    emitida_em: Mapped[datetime | None] = mapped_column(DateTime)
    autorizada_em: Mapped[datetime | None] = mapped_column(DateTime)  # protNFe/dhRecbto
    protocolo: Mapped[str | None] = mapped_column(String(20))
    recebida_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)
    origem: Mapped[OrigemNota] = mapped_column(enum_coluna(OrigemNota))
    estado: Mapped[EstadoNota] = mapped_column(enum_coluna(EstadoNota), index=True)
    manifestacao: Mapped[Manifestacao] = mapped_column(
        enum_coluna(Manifestacao), default=Manifestacao.SEM
    )
    valor_total: Mapped[Centavos | None]  # vNF
    valor_produtos: Mapped[Centavos | None]  # vProd do total
    xml: Mapped[str | None] = mapped_column(TextoGrande)
    arquivo_nome: Mapped[str | None] = mapped_column(String(255))
    aviso: Mapped[str | None] = mapped_column(String(300))  # ex.: destinatário diferente

    erro_codigo: Mapped[ErroNota | None] = mapped_column(enum_coluna(ErroNota))
    erro_detalhe: Mapped[str | None] = mapped_column(String(1000))
    duplicada_de_id: Mapped[int | None] = mapped_column(ForeignKey("nota.id"))
    descartada_em: Mapped[datetime | None] = mapped_column(DateTime)
    # O fornecedor cancelou a nota no site do governo (dúvida 71). Só marca e avisa; nada muda sozinho.
    cancelada_em: Mapped[datetime | None] = mapped_column(DateTime)

    margem_nota: Mapped[Percentual | None]  # "30% ✎" da etapa 3, só para esta nota
    aberta_em: Mapped[datetime | None] = mapped_column(DateTime)
    ciencia_em: Mapped[datetime | None] = mapped_column(DateTime)
    ciencia_automatica: Mapped[bool | None]
    decidida_em: Mapped[datetime | None] = mapped_column(DateTime)
    decidida_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    etiquetas_concluidas_em: Mapped[datetime | None] = mapped_column(DateTime)
    importada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    nsu: Mapped[str | None] = mapped_column(String(15))  # distribuição DF-e (encontro 10)
    criado_em: Mapped[CriadoEm]

    fornecedor: Mapped[Fornecedor | None] = relationship()
    itens: Mapped[list["ItemNota"]] = relationship(
        back_populates="nota", order_by="ItemNota.n_item", cascade="all, delete-orphan"
    )
    parcelas: Mapped[list["Parcela"]] = relationship(
        back_populates="nota", order_by="Parcela.vencimento", cascade="all, delete-orphan"
    )


class ItemNota(Base):
    """Item `det/prod` do XML, guardado como veio. O que é calculado (custo,
    sugestão, estado) sai da análise; a decisão fica no rascunho."""

    __tablename__ = "item_nota"
    __table_args__ = (UniqueConstraint("nota_id", "n_item"), MYSQL_TABLE_OPTS)

    id: Mapped[int] = mapped_column(primary_key=True)
    nota_id: Mapped[int] = mapped_column(ForeignKey("nota.id"))
    n_item: Mapped[int]
    c_prod: Mapped[str] = mapped_column(String(60))
    c_ean: Mapped[str | None] = mapped_column(String(14))
    x_prod: Mapped[str] = mapped_column(String(120))
    ncm: Mapped[str | None] = mapped_column(String(8))
    cfop: Mapped[str | None] = mapped_column(String(4))
    u_com: Mapped[str] = mapped_column(String(6))
    q_com: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    v_un_com: Mapped[Decimal] = mapped_column(Numeric(21, 10))
    v_prod: Mapped[Centavos]
    # cEANTrib: em caixa ou display costuma ser o código da unidade avulsa (servicos/gtin.py).
    c_ean_trib: Mapped[str | None] = mapped_column(String(14))
    u_trib: Mapped[str | None] = mapped_column(String(6))
    q_trib: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    v_un_trib: Mapped[Decimal | None] = mapped_column(Numeric(21, 10))
    # Guardados, mas fora do cálculo do custo (D6).
    v_frete: Mapped[Centavos | None]
    v_seg: Mapped[Centavos | None]
    v_desc: Mapped[Centavos | None]
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produto.id"), index=True)

    nota: Mapped[Nota] = relationship(back_populates="itens")


class Parcela(Base):
    """Duplicata da nota (`cobr/dup`) ou conta lançada à mão (F1).
    Só vira conta a pagar (ABERTA) quando a nota é aplicada."""

    __tablename__ = "parcela"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    nota_id: Mapped[int | None] = mapped_column(ForeignKey("nota.id"), index=True)
    fornecedor_id: Mapped[int | None] = mapped_column(ForeignKey("fornecedor.id"), index=True)
    numero: Mapped[str | None] = mapped_column(String(60))  # nDup
    descricao: Mapped[str | None] = mapped_column(String(200))
    vencimento: Mapped[date] = mapped_column(Date, index=True)  # dVenc
    valor: Mapped[Centavos]  # vDup
    situacao: Mapped[SituacaoParcela] = mapped_column(enum_coluna(SituacaoParcela), index=True)
    paga_em: Mapped[date | None] = mapped_column(Date)
    valor_pago: Mapped[Centavos | None]
    forma_pagamento: Mapped[str | None] = mapped_column(String(20))
    observacao: Mapped[str | None] = mapped_column(String(300))
    do_xml: Mapped[bool] = mapped_column(default=False, server_default=text("0"))  # veio em cobr/dup
    criado_em: Mapped[CriadoEm]

    nota: Mapped[Nota | None] = relationship(back_populates="parcelas")
    fornecedor: Mapped[Fornecedor | None] = relationship()


class RascunhoNota(Base):
    """Escolhas da revisão (etapas 2 e 3) ainda não aplicadas, por item:
    preço manual, "terminar em", decisão, cadastro rápido, vínculo, entrada no
    estoque, redução confirmada. A margem da nota fica em Nota.margem_nota."""

    __tablename__ = "rascunho_nota"
    __table_args__ = MYSQL_TABLE_OPTS

    nota_id: Mapped[int] = mapped_column(ForeignKey("nota.id"), primary_key=True)
    # {"itens": {"<item_id>": {...}}, "parcelas_extras": [...]}
    escolhas: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    salvo_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
