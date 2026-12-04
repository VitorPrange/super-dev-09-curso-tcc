"""Importar o XML de uma NF-e (N5): ler, validar e gravar nota, itens e parcelas.
A mesma função serve para o envio manual e, no encontro 10, para a SEFAZ."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Configuracao, Fornecedor, ItemNota, Nota, Parcela, Usuario
from app.models.enums import EstadoNota, OrigemNota, SituacaoParcela, TipoHistorico
from app.servicos import historico, nfe


class StatusImportacao(StrEnum):
    PRONTA = "PRONTA"
    DUPLICADA = "DUPLICADA"
    ERRO = "ERRO"


@dataclass
class Resultado:
    arquivo: str
    status: StatusImportacao
    nota_id: int | None  # None: nada foi gravado (arquivo com problema ou nota repetida)
    mensagem: str
    aviso: str | None = None
    duplicada_de_id: int | None = None


def texto_do_xml(conteudo: bytes) -> str:
    """O XML vai para o banco como texto. NF-e é UTF-8; latin-1 é o plano B."""
    try:
        return conteudo.decode("utf-8")
    except UnicodeDecodeError:
        return conteudo.decode("latin-1")


def fornecedor_do_emitente(db: Session, documento: str, nome: str | None) -> Fornecedor:
    """Cria o fornecedor na primeira nota do emitente; depois reaproveita pelo CNPJ/CPF."""
    f = db.scalar(select(Fornecedor).where(Fornecedor.cnpj == documento))
    if f is None:
        f = Fornecedor(cnpj=documento, nome=nome or documento)
        db.add(f)
        db.flush()
    elif nome and not f.nome:
        f.nome = nome
    return f


def importar(
    db: Session, arquivo: str, conteudo: bytes, usuario: Usuario | None,
    origem: OrigemNota = OrigemNota.MANUAL,
) -> Resultado:
    """Grava e dá commit de um arquivo. Arquivo com problema ou nota repetida não grava nada:
    só volta o aviso para a tela de importação, e os outros arquivos seguem."""
    try:
        lida = nfe.ler(conteudo)
    except nfe.ErroLeitura as e:
        mensagem = f"{e.mensagem}. {e.detalhe}".strip(" .") if e.detalhe else e.mensagem
        return Resultado(arquivo, StatusImportacao.ERRO, None, mensagem)

    existente = db.scalar(select(Nota).where(Nota.chave == lida.chave))
    if existente is not None:
        return _duplicada(arquivo, existente)

    aviso = None
    config = db.get(Configuracao, 1)
    if config and config.cnpj_loja and lida.destinatario_documento and lida.destinatario_documento != config.cnpj_loja:
        aviso = f"Esta nota foi feita para outro CNPJ ({lida.destinatario_documento}), não o da loja"

    fornecedor = (
        fornecedor_do_emitente(db, lida.emitente_documento, lida.emitente_nome)
        if lida.emitente_documento else None
    )
    nota = Nota(
        chave=lida.chave,
        numero=lida.numero,
        serie=lida.serie,
        fornecedor_id=fornecedor.id if fornecedor else None,
        emitente_documento=lida.emitente_documento,
        emitente_nome=lida.emitente_nome,
        destinatario_documento=lida.destinatario_documento,
        emitida_em=lida.emitida_em,
        autorizada_em=lida.autorizada_em,
        protocolo=lida.protocolo,
        recebida_em=datetime.now(),
        origem=origem,
        estado=EstadoNota.AGUARDANDO_APROVACAO,
        valor_total=lida.valor_total,
        valor_produtos=lida.valor_produtos,
        xml=texto_do_xml(conteudo),
        arquivo_nome=arquivo[:255],
        aviso=aviso,
        importada_por_id=usuario.id if usuario else None,
    )
    nota.itens = [ItemNota(**vars(i)) for i in lida.itens]
    nota.parcelas = [
        Parcela(
            numero=d.numero, vencimento=d.vencimento, valor=d.valor,
            situacao=SituacaoParcela.PREVISTA, fornecedor_id=nota.fornecedor_id, do_xml=True,
        )
        for d in lida.duplicatas
    ]
    db.add(nota)
    try:
        db.flush()
    except IntegrityError:  # outra importação gravou a mesma chave agora há pouco
        db.rollback()
        existente = db.scalar(select(Nota).where(Nota.chave == lida.chave))
        assert existente is not None
        return _duplicada(arquivo, existente)

    historico.registrar(
        db, TipoHistorico.NOTA_IMPORTADA,
        f"NF-e {nota.numero or '?'} de {nota.emitente_nome or 'fornecedor'} importada "
        f"({len(nota.itens)} itens)",
        usuario, entidade="nota", entidade_id=nota.id,
    )
    db.commit()
    return Resultado(arquivo, StatusImportacao.PRONTA, nota.id, "Pronta para análise", aviso)


def _duplicada(arquivo: str, existente: Nota) -> Resultado:
    quando = existente.recebida_em.strftime("%d/%m/%Y")
    numero = f"NF-e {existente.numero} " if existente.numero else "Esta nota "
    return Resultado(
        arquivo, StatusImportacao.DUPLICADA, None, f"{numero}já foi importada em {quando}. Nada foi gravado de novo.",
        duplicada_de_id=existente.id,
    )
