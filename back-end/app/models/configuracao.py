from decimal import Decimal

from sqlalchemy import CheckConstraint, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import MYSQL_TABLE_OPTS, Base
from app.models.enums import DocumentoVenda, ModoCiencia, ModoEntradaEstoque
from app.models.tipos import AtualizadoEm, Percentual, Quantidade, enum_coluna


class Configuracao(Base):
    """Linha única (id = 1) com as opções da loja: C1, C2, C4, C5 e C8."""

    __tablename__ = "configuracao"
    __table_args__ = (
        CheckConstraint("id = 1", name="linha_unica"),
        MYSQL_TABLE_OPTS,
    )

    # Sem AUTO_INCREMENT: o MySQL não aceita CHECK em coluna auto-incremento.
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False, default=1)

    # C1 — Loja
    nome_loja: Mapped[str] = mapped_column(String(120), default="")
    cnpj_loja: Mapped[str | None] = mapped_column(String(14))
    contato_loja: Mapped[str | None] = mapped_column(String(120))
    cep_loja: Mapped[str | None] = mapped_column(String(8))
    rua_loja: Mapped[str | None] = mapped_column(String(255))
    numero_loja: Mapped[str | None] = mapped_column(String(10))  # texto: aceita "S/N" e "120 A"
    complemento_loja: Mapped[str | None] = mapped_column(String(60))
    bairro_loja: Mapped[str | None] = mapped_column(String(60))
    cidade_loja: Mapped[str | None] = mapped_column(String(60))
    uf_loja: Mapped[str | None] = mapped_column(String(2))  # sigla do estado (SC); vai na busca de notas

    # C2 — Preços
    margem_global: Mapped[Percentual] = mapped_column(default=Decimal("30.00"))
    # Ligado por padrão: o preço sugerido já sai arredondado (109,85 → 109,90).
    arredondar_precos: Mapped[bool] = mapped_column(default=True, server_default=text("1"))
    margem_definida: Mapped[bool] = mapped_column(default=False, server_default=text("0"))  # X2, passo 1

    # C6 — Avisos do sino que a usuária desligou (tipos separados por vírgula).
    avisos_desligados: Mapped[str] = mapped_column(String(255), default="", server_default=text("''"))

    # C4 — Estoque e vendas
    modo_entrada_estoque: Mapped[ModoEntradaEstoque] = mapped_column(
        enum_coluna(ModoEntradaEstoque), default=ModoEntradaEstoque.POR_ITEM
    )
    permitir_saldo_negativo: Mapped[bool] = mapped_column(default=False)
    pedir_forma_pagamento: Mapped[bool] = mapped_column(default=True)
    estoque_minimo_padrao: Mapped[Quantidade] = mapped_column(default=Decimal("0"))
    # Vender, dar saída e contar só em números inteiros (produtos a granel, em kg/litro/metro, continuam com decimais).
    quantidade_inteira: Mapped[bool] = mapped_column(default=False, server_default=text("0"))
    # Tipo de nota marcado nas próximas vendas (ainda não é emitida).
    documento_venda: Mapped[DocumentoVenda] = mapped_column(
        enum_coluna(DocumentoVenda), default=DocumentoVenda.NFCE, server_default=text("'NFCE'")
    )

    # C5 — SEFAZ
    modo_ciencia: Mapped[ModoCiencia] = mapped_column(
        enum_coluna(ModoCiencia), default=ModoCiencia.MANUAL
    )
    dias_lembrete_manifestacao: Mapped[int] = mapped_column(default=30)

    # C8 — Vendas restritas: opção de visibilidade e liga/desliga de cada regra.
    # Padrões do mapa: A1–A3 ligadas, A4 e A5 (menos precisas) desligadas.
    mostrar_restritos: Mapped[bool] = mapped_column(default=True)
    regra_ncm_ativa: Mapped[bool] = mapped_column(default=True, server_default=text("1"))
    regra_categoria_ativa: Mapped[bool] = mapped_column(default=True, server_default=text("1"))
    regra_lista_ativa: Mapped[bool] = mapped_column(default=True, server_default=text("1"))
    regra_palavra_ativa: Mapped[bool] = mapped_column(default=False, server_default=text("0"))
    regra_fornecedor_ativa: Mapped[bool] = mapped_column(default=False, server_default=text("0"))

    # C9 — Pix: dados para o QR code com o valor da venda (Pix estático, sem banco no meio).
    pix_tipo_chave: Mapped[str | None] = mapped_column(String(10))  # CPF, CNPJ, TELEFONE, EMAIL, ALEATORIA
    pix_chave: Mapped[str | None] = mapped_column(String(77))
    pix_nome: Mapped[str | None] = mapped_column(String(25))  # nome do recebedor, como aparece no app do banco
    pix_cidade: Mapped[str | None] = mapped_column(String(15))

    atualizado_em: Mapped[AtualizadoEm]
