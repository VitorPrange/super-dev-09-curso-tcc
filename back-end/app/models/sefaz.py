from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import MYSQL_TABLE_OPTS, Base
from app.models.enums import SituacaoEvento, TipoEvento
from app.models.tipos import AtualizadoEm, CriadoEm, enum_coluna


class EstadoSefaz(Base):
    """Linha única (id = 1): certificado enviado e controle da distribuição DF-e por NSU (C5, X5).
    O arquivo .pfx fica em back-end/secrets/, nunca no banco."""

    __tablename__ = "estado_sefaz"
    __table_args__ = (CheckConstraint("id = 1", name="linha_unica"), MYSQL_TABLE_OPTS)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False, default=1)
    ambiente: Mapped[int] = mapped_column(default=2)  # tpAmb: 1 produção, 2 homologação
    ult_nsu: Mapped[str] = mapped_column(String(15), default="0" * 15)
    max_nsu: Mapped[str | None] = mapped_column(String(15))
    ultima_consulta_em: Mapped[datetime | None] = mapped_column(DateTime)
    ultimo_cstat: Mapped[str | None] = mapped_column(String(4))
    ultimo_motivo: Mapped[str | None] = mapped_column(String(255))
    ultimos_documentos: Mapped[int] = mapped_column(default=0)
    bloqueado_ate: Mapped[datetime | None] = mapped_column(DateTime)  # depois do cStat 137/656
    erro_conexao: Mapped[str | None] = mapped_column(String(300))
    certificado_titular: Mapped[str | None] = mapped_column(String(160))
    certificado_cnpj: Mapped[str | None] = mapped_column(String(14))
    certificado_validade: Mapped[date | None] = mapped_column(Date)
    certificado_enviado_em: Mapped[datetime | None] = mapped_column(DateTime)
    atualizado_em: Mapped[AtualizadoEm]


class EventoNota(Base):
    """Ciência (210210) e manifestação final (210200/210220/210240) de uma nota. Nunca apagado."""

    __tablename__ = "evento_nota"
    __table_args__ = MYSQL_TABLE_OPTS

    id: Mapped[int] = mapped_column(primary_key=True)
    nota_id: Mapped[int] = mapped_column(ForeignKey("nota.id"), index=True)
    tipo: Mapped[TipoEvento] = mapped_column(enum_coluna(TipoEvento))
    sequencia: Mapped[int] = mapped_column(default=1)  # nSeqEvento
    justificativa: Mapped[str | None] = mapped_column(String(255))  # xJust (só 210240)
    automatico: Mapped[bool] = mapped_column(default=False)
    situacao: Mapped[SituacaoEvento] = mapped_column(enum_coluna(SituacaoEvento))
    cstat: Mapped[str | None] = mapped_column(String(4))
    motivo: Mapped[str | None] = mapped_column(String(255))
    protocolo: Mapped[str | None] = mapped_column(String(20))
    xml_enviado: Mapped[str | None] = mapped_column(String(4000))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    criado_em: Mapped[CriadoEm]
