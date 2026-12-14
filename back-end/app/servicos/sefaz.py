"""SEFAZ em homologação (encontro 10): certificado A1, distribuição DF-e por NSU, ciência e manifestação
(assinadas com o certificado da loja), e aviso de nota cancelada pelo fornecedor.

O que NÃO foi verificado contra a SEFAZ de verdade está marcado com PLACEHOLDER. Sem um
certificado da loja, o fluxo inteiro foi testado só com respostas de exemplo (tests/test_sefaz.py).

Referências usadas (não verificadas por mim nesta sessão, conferir no Portal da NF-e):
- NT 2014.002 (distribuição DF-e): distDFeInt versão 1.01, ultNSU, cStat 137/138, docZip em gzip+base64.
- NT 2020.001 (manifestação do destinatário): eventos 210200/210210/210220/210240, xJust de 15 a 255.
"""

import base64
import gzip
import hashlib
import re
import tempfile
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, pkcs12
from cryptography.x509.oid import NameOID
from lxml import etree
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.caminhos import PASTA_DADOS
from app.config import get_settings
from app.models import Configuracao, EstadoSefaz, EventoNota, ItemNota, Nota, Parcela, Usuario
from app.models.enums import (
    EstadoNota,
    Manifestacao,
    ModoCiencia,
    OrigemNota,
    SituacaoEvento,
    SituacaoParcela,
    TipoEvento,
    TipoHistorico,
)
from app.servicos import historico, nfe
from app.servicos.importacao import fornecedor_do_emitente, importar, texto_do_xml

NS = "http://www.portalfiscal.inf.br/nfe"
NS_WSDL_DIST = "http://www.portalfiscal.inf.br/nfe/wsdl/NFeDistribuicaoDFe"
NS_WSDL_EVENTO = "http://www.portalfiscal.inf.br/nfe/wsdl/NFeRecepcaoEvento4"
NS_DSIG = "http://www.w3.org/2000/09/xmldsig#"
C14N = "http://www.w3.org/TR/2001/REC-xml-c14n-20010315"
TIPO_CANCELAMENTO = "110111"  # evento da própria NF-e: o fornecedor cancelou a nota (dúvida 71)

# Ambiente nacional (AN) em homologação. PLACEHOLDER: endereços tirados da documentação, não testados.
URL_DISTRIBUICAO = {
    2: "https://hom1.nfe.fazenda.gov.br/NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx",
    1: "https://www1.nfe.fazenda.gov.br/NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx",
}
URL_EVENTO = {
    2: "https://hom1.nfe.fazenda.gov.br/NFeRecepcaoEvento4/NFeRecepcaoEvento4.asmx",
    1: "https://www.nfe.fazenda.gov.br/NFeRecepcaoEvento4/NFeRecepcaoEvento4.asmx",
}

# UF de quem consulta (cUFAutor): o código do IBGE do estado da loja (Configurações > Loja, dúvida 63).
# Sem estado preenchido, usa Santa Catarina (42), que é onde fica a loja do TCC.
CODIGO_UF = {
    "RO": "11", "AC": "12", "AM": "13", "RR": "14", "PA": "15", "AP": "16", "TO": "17", "MA": "21", "PI": "22",
    "CE": "23", "RN": "24", "PB": "25", "PE": "26", "AL": "27", "SE": "28", "BA": "29", "MG": "31", "ES": "32",
    "RJ": "33", "SP": "35", "PR": "41", "SC": "42", "RS": "43", "MS": "50", "MT": "51", "GO": "52", "DF": "53",
}
UF_PADRAO = "SC"

INTERVALO_MINIMO = timedelta(hours=1)  # no máximo uma busca por hora
BLOQUEIO = timedelta(hours=1)  # depois de cStat 137 (nada novo) ou 656 (consumo indevido)
MAX_LOTES_POR_BUSCA = 10  # cada lote traz até 50 documentos

DESCRICAO_EVENTO = {
    TipoEvento.CIENCIA: "Ciencia da Operacao",
    TipoEvento.CONFIRMACAO: "Confirmacao da Operacao",
    TipoEvento.DESCONHECIMENTO: "Desconhecimento da Operacao",
    TipoEvento.NAO_REALIZADA: "Operacao nao Realizada",
}
MANIFESTACAO_DO_EVENTO = {
    TipoEvento.CIENCIA: Manifestacao.CIENCIA,
    TipoEvento.CONFIRMACAO: Manifestacao.CONFIRMADA,
    TipoEvento.DESCONHECIMENTO: Manifestacao.DESCONHECIDA,
    TipoEvento.NAO_REALIZADA: Manifestacao.NAO_REALIZADA,
}


class ErroSefaz(Exception):
    """Mensagem pronta para a tela."""


# ---------------------------------------------------------------- estado e certificado


def estado(db: Session) -> EstadoSefaz:
    e = db.get(EstadoSefaz, 1)
    if e is None:
        e = EstadoSefaz(id=1, ambiente=2, ult_nsu="0" * 15, ultimos_documentos=0)
        db.add(e)
        db.flush()
    return e


def _pasta_segredos() -> Path:
    caminho = get_settings().certificado_path
    caminho = caminho if caminho.is_absolute() else PASTA_DADOS / caminho
    return caminho.parent


def caminho_certificado() -> Path:
    return _pasta_segredos() / "certificado.pfx"


def _caminho_senha() -> Path:
    return _pasta_segredos() / "certificado.senha"


def _senha() -> str:
    """A do .env (CERTIFICADO_SENHA) vence; senão a gravada no envio do certificado."""
    senha = get_settings().certificado_senha
    if senha:
        return senha
    arquivo = _caminho_senha()
    return arquivo.read_text(encoding="utf-8") if arquivo.exists() else ""


@dataclass
class Certificado:
    titular: str
    cnpj: str | None
    validade: date


def ler_certificado(conteudo: bytes, senha: str) -> tuple[Certificado, object, object]:
    """Abre o .pfx (PKCS#12). Devolve os dados, a chave e o certificado."""
    try:
        chave, cert, _ = pkcs12.load_key_and_certificates(conteudo, senha.encode() if senha else None)
    except ValueError as e:
        raise ErroSefaz("Não foi possível abrir o certificado: confira o arquivo .pfx e a senha") from e
    if chave is None or cert is None:
        raise ErroSefaz("O arquivo não tem a chave e o certificado juntos (precisa ser um A1 .pfx)")
    nomes = cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
    cn = str(nomes[0].value) if nomes else ""
    # e-CNPJ ICP-Brasil: CN = "RAZAO SOCIAL:12345678000190". PLACEHOLDER: o CNPJ também está no
    # otherName 2.16.76.1.3.3 do SubjectAltName, que não li.
    achado = re.search(r"(\d{14})", cn)
    titular = cn.split(":")[0].strip() or cn
    return Certificado(titular, achado.group(1) if achado else None, cert.not_valid_after_utc.date()), chave, cert


def salvar_certificado(db: Session, conteudo: bytes, senha: str, usuario: Usuario | None) -> EstadoSefaz:
    dados, _, _ = ler_certificado(conteudo, senha)
    if dados.validade < date.today():
        raise ErroSefaz(f"Certificado vencido em {dados.validade:%d/%m/%Y}")
    pasta = _pasta_segredos()
    pasta.mkdir(parents=True, exist_ok=True)
    caminho_certificado().write_bytes(conteudo)
    # Dúvida 64 (jeito A): a senha fica num arquivo dentro de secrets/, fora do git e do banco.
    _caminho_senha().write_text(senha, encoding="utf-8")
    e = estado(db)
    e.certificado_titular = dados.titular[:160]
    e.certificado_cnpj = dados.cnpj
    e.certificado_validade = dados.validade
    e.certificado_enviado_em = datetime.now()
    e.erro_conexao = None
    config = db.get(Configuracao, 1)
    aviso = ""
    if config and config.cnpj_loja and dados.cnpj and dados.cnpj != config.cnpj_loja:
        aviso = f" (CNPJ {nfe.formatar_documento(dados.cnpj)} diferente do CNPJ da loja)"
    historico.registrar(
        db, TipoHistorico.CONFIGURACAO, f"Certificado digital enviado: {dados.titular}{aviso}", usuario,
        entidade="sefaz", depois={"validade": dados.validade.isoformat(), "cnpj": dados.cnpj},
    )
    db.commit()
    return e


def limpar_temporarios() -> None:
    """Ao ligar: apaga a chave do certificado que uma queda de energia no meio de um envio possa ter deixado."""
    for padrao in ("tmp*.pem", "tmp*.key"):
        for arquivo in _pasta_segredos().glob(padrao):
            arquivo.unlink(missing_ok=True)


def tem_certificado() -> bool:
    return caminho_certificado().exists()


# ---------------------------------------------------------------- distribuição DF-e


def xml_dist_dfe(cnpj: str, ult_nsu: str, ambiente: int, uf: str | None = None) -> str:
    codigo = CODIGO_UF.get((uf or UF_PADRAO).upper(), CODIGO_UF[UF_PADRAO])
    return (
        f'<distDFeInt xmlns="{NS}" versao="1.01"><tpAmb>{ambiente}</tpAmb><cUFAutor>{codigo}</cUFAutor>'
        f"<CNPJ>{cnpj}</CNPJ><distNSU><ultNSU>{ult_nsu.zfill(15)}</ultNSU></distNSU></distDFeInt>"
    )


def envelope(corpo: str, metodo: str, ns_wsdl: str) -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<soap12:Envelope xmlns:soap12="http://www.w3.org/2003/05/soap-envelope"><soap12:Body>'
        f'<{metodo} xmlns="{ns_wsdl}"><nfeDadosMsg>{corpo}</nfeDadosMsg></{metodo}>'
        "</soap12:Body></soap12:Envelope>"
    )


def _postar(url: str, xml: str, acao: str) -> bytes:
    """POST SOAP 1.2 com o certificado no TLS (autenticação mútua)."""
    import requests  # só aqui: os testes não chegam nesta função

    conteudo = caminho_certificado().read_bytes()
    _, chave, cert = ler_certificado(conteudo, _senha())
    pasta = _pasta_segredos()
    # requests só aceita certificado em arquivo PEM: arquivos temporários dentro de secrets/, apagados no fim.
    with tempfile.NamedTemporaryFile("wb", suffix=".pem", dir=pasta, delete=False) as fc, \
         tempfile.NamedTemporaryFile("wb", suffix=".key", dir=pasta, delete=False) as fk:
        fc.write(cert.public_bytes(Encoding.PEM))  # type: ignore[attr-defined]
        fk.write(chave.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()))  # type: ignore[attr-defined]
    try:
        # PLACEHOLDER (dúvida 65): os servidores da SEFAZ usam a cadeia ICP-Brasil, que pode não estar
        # no certifi. SEFAZ_CA_BUNDLE no .env aponta para o arquivo da cadeia; sem ele, verificação padrão.
        verificar: str | bool = get_settings().sefaz_ca_bundle or True
        r = requests.post(
            url, data=xml.encode("utf-8"), cert=(fc.name, fk.name), verify=verificar, timeout=30,
            headers={"Content-Type": f'application/soap+xml; charset=utf-8; action="{acao}"'},
        )
    except requests.RequestException as e:
        raise ErroSefaz(f"Sem conexão com a SEFAZ: {type(e).__name__}") from e
    finally:
        Path(fc.name).unlink(missing_ok=True)
        Path(fk.name).unlink(missing_ok=True)
    if r.status_code != 200:
        raise ErroSefaz(f"A SEFAZ respondeu HTTP {r.status_code}")
    return r.content


@dataclass
class ResultadoBusca:
    cstat: str
    motivo: str
    novas: int = 0  # notas criadas (resumo ou completas)
    completadas: int = 0  # resumos que receberam o XML completo
    ignorados: int = 0  # eventos e documentos repetidos
    canceladas: int = 0  # notas que o fornecedor cancelou
    notas: list[int] = field(default_factory=list)


def _texto(no, caminho: str) -> str | None:
    achado = no.find(caminho, namespaces={"n": NS})
    return achado.text.strip() if achado is not None and achado.text else None


def _data(texto: str | None) -> datetime | None:
    if not texto:
        return None
    try:
        return datetime.fromisoformat(texto).replace(tzinfo=None)
    except ValueError:
        return None


def _numero_da_chave(chave: str) -> tuple[str, str]:
    """Chave de 44 dígitos: cUF(2) AAMM(4) CNPJ(14) mod(2) série(3) nNF(9) …"""
    return str(int(chave[25:34])), str(int(chave[22:25]))


def _resumo(db: Session, doc: etree._Element, nsu: str, usuario: Usuario | None) -> Nota | None:
    """resNFe: só o resumo (emitente, valor). Os itens chegam depois da ciência."""
    chave = _texto(doc, "n:chNFe")
    if not chave or db.scalar(select(Nota.id).where(Nota.chave == chave)) is not None:
        return None
    documento = _texto(doc, "n:CNPJ") or _texto(doc, "n:CPF")
    nome = _texto(doc, "n:xNome")
    fornecedor = fornecedor_do_emitente(db, documento, nome) if documento and len(documento) == 14 else None
    numero, serie = _numero_da_chave(chave)
    nota = Nota(
        chave=chave, numero=numero, serie=serie, fornecedor_id=fornecedor.id if fornecedor else None,
        emitente_documento=documento, emitente_nome=nome, emitida_em=_data(_texto(doc, "n:dhEmi")),
        autorizada_em=_data(_texto(doc, "n:dhRecbto")), protocolo=_texto(doc, "n:nProt"),
        recebida_em=datetime.now(), origem=OrigemNota.SEFAZ, estado=EstadoNota.AGUARDANDO_CIENCIA,
        valor_total=nfe.centavos(_texto(doc, "n:vNF")), nsu=nsu,
    )
    db.add(nota)
    db.flush()
    historico.registrar(
        db, TipoHistorico.NOTA_IMPORTADA, f"Resumo da {historico.nome_nota(nota)} recebido da SEFAZ",
        usuario, entidade="nota", entidade_id=nota.id,
    )
    if _texto(doc, "n:cSitNFe") == "3":  # o resumo já chegou dizendo que a nota foi cancelada
        marcar_cancelada(db, nota, usuario)
    return nota


def _completar(db: Session, nota: Nota, conteudo: bytes, usuario: Usuario | None) -> bool:
    """procNFe de uma nota que só tinha o resumo: itens, duplicatas e XML."""
    try:
        lida = nfe.ler(conteudo)
    except nfe.ErroLeitura:
        return False
    nota.xml = texto_do_xml(conteudo)
    nota.valor_total = lida.valor_total
    nota.valor_produtos = lida.valor_produtos
    nota.destinatario_documento = lida.destinatario_documento
    nota.autorizada_em = lida.autorizada_em or nota.autorizada_em
    nota.protocolo = lida.protocolo or nota.protocolo
    nota.itens = [ItemNota(**vars(i)) for i in lida.itens]
    nota.parcelas = [
        Parcela(numero=d.numero, vencimento=d.vencimento, valor=d.valor, situacao=SituacaoParcela.PREVISTA,
                fornecedor_id=nota.fornecedor_id, do_xml=True)
        for d in lida.duplicatas
    ]
    nota.estado = EstadoNota.AGUARDANDO_APROVACAO
    historico.registrar(
        db, TipoHistorico.NOTA_IMPORTADA, f"Itens da {historico.nome_nota(nota)} recebidos da SEFAZ ({len(nota.itens)} itens)",
        usuario, entidade="nota", entidade_id=nota.id,
    )
    return True


def marcar_cancelada(db: Session, nota: Nota, usuario: Usuario | None) -> bool:
    """Dúvida 71, opção 2: só marca e avisa. Estoque, preços e contas não mudam sozinhos."""
    if nota.cancelada_em is not None:
        return False
    nota.cancelada_em = datetime.now()
    historico.registrar(
        db, TipoHistorico.NOTA_IMPORTADA,
        f"{historico.nome_nota(nota)} cancelada pelo fornecedor", usuario,
        entidade="nota", entidade_id=nota.id,
    )
    return True


def _cancelamento(db: Session, conteudo: bytes, usuario: Usuario | None) -> bool:
    """resEvento / procEventoNFe de cancelamento (110111) de uma nota que já está no Pet Agro."""
    try:
        doc = etree.fromstring(conteudo, etree.XMLParser(resolve_entities=False, no_network=True))
    except etree.XMLSyntaxError:
        return False
    if _texto(doc, ".//n:tpEvento") != TIPO_CANCELAMENTO:
        return False
    chave = _texto(doc, ".//n:chNFe")
    nota = db.scalar(select(Nota).where(Nota.chave == chave)) if chave else None
    return nota is not None and marcar_cancelada(db, nota, usuario)


def processar_resposta(db: Session, resposta: bytes, usuario: Usuario | None = None) -> ResultadoBusca:
    """Lê o retDistDFeInt (com ou sem envelope SOAP), grava as notas e avança o NSU. Dá commit."""
    try:
        raiz = etree.fromstring(resposta, etree.XMLParser(resolve_entities=False, no_network=True))
    except etree.XMLSyntaxError as e:
        raise ErroSefaz("Resposta da SEFAZ ilegível") from e
    ret = raiz if etree.QName(raiz).localname == "retDistDFeInt" else raiz.find(f".//{{{NS}}}retDistDFeInt")
    if ret is None:
        raise ErroSefaz("Resposta da SEFAZ sem retDistDFeInt")
    e = estado(db)
    cstat = _texto(ret, "n:cStat") or "?"
    motivo = _texto(ret, "n:xMotivo") or ""
    resultado = ResultadoBusca(cstat, motivo)
    agora = datetime.now()
    e.ultima_consulta_em = agora
    e.ultimo_cstat = cstat
    e.ultimo_motivo = motivo[:255]
    e.erro_conexao = None
    if ult := _texto(ret, "n:ultNSU"):
        e.ult_nsu = ult.zfill(15)
    if mx := _texto(ret, "n:maxNSU"):
        e.max_nsu = mx.zfill(15)

    if cstat in ("137", "656"):  # nada novo / consumo indevido: esperar 1 hora
        e.bloqueado_ate = agora + BLOQUEIO
    elif cstat == "138":
        e.bloqueado_ate = None
        config = db.get(Configuracao, 1)
        automatico = config is not None and config.modo_ciencia is ModoCiencia.AUTOMATICA
        for doc_zip in ret.iterfind(f"{{{NS}}}loteDistDFeInt/{{{NS}}}docZip"):
            nsu = doc_zip.get("NSU", "")
            schema = doc_zip.get("schema", "")
            try:
                conteudo = gzip.decompress(base64.b64decode(doc_zip.text or ""))
            except (ValueError, OSError):
                resultado.ignorados += 1
                continue
            if schema.startswith("resNFe"):
                doc = etree.fromstring(conteudo, etree.XMLParser(resolve_entities=False, no_network=True))
                nota = _resumo(db, doc, nsu, usuario)
                if nota is None:
                    resultado.ignorados += 1
                    continue
                resultado.novas += 1
                resultado.notas.append(nota.id)
                if automatico:
                    registrar_evento(db, nota, TipoEvento.CIENCIA, None, usuario, automatico=True)
            elif schema.startswith("procNFe"):
                chave = re.search(rb"Id=\"NFe(\d{44})\"", conteudo)
                existente = db.scalar(select(Nota).where(Nota.chave == chave.group(1).decode())) if chave else None
                if existente is not None and existente.estado in (EstadoNota.AGUARDANDO_CIENCIA, EstadoNota.BAIXANDO_ITENS):
                    if _completar(db, existente, conteudo, usuario):
                        existente.nsu = nsu
                        resultado.completadas += 1
                        resultado.notas.append(existente.id)
                    continue
                if existente is not None:
                    resultado.ignorados += 1
                    continue
                db.flush()
                r = importar(db, f"NSU-{nsu}.xml", conteudo, usuario, origem=OrigemNota.SEFAZ)  # dá commit
                e = estado(db)
                if r.nota_id:
                    nova = db.get(Nota, r.nota_id)
                    if nova is not None:
                        nova.nsu = nsu
                    resultado.novas += 1
                    resultado.notas.append(r.nota_id)
            elif schema.startswith(("resEvento", "procEventoNFe")):
                # Eventos de notas. Só o cancelamento pelo fornecedor interessa (dúvida 71); o resto é ignorado.
                if _cancelamento(db, conteudo, usuario):
                    resultado.canceladas += 1
                else:
                    resultado.ignorados += 1
            else:
                resultado.ignorados += 1
    e.ultimos_documentos = resultado.novas + resultado.completadas
    db.commit()
    return resultado


def pode_buscar(db: Session) -> str | None:
    """Motivo para não buscar agora, ou None."""
    if not tem_certificado():
        return "Envie o certificado digital antes de buscar notas"
    e = estado(db)
    agora = datetime.now()
    if e.bloqueado_ate and e.bloqueado_ate > agora:
        minutos = int((e.bloqueado_ate - agora).total_seconds() // 60) + 1
        return f"A SEFAZ só aceita uma nova busca em {minutos} min (limite de 1 por hora)"
    return None


def proxima_busca(db: Session) -> datetime | None:
    """Quando a próxima busca fica liberada; None se já pode (ou sem certificado)."""
    e = estado(db)
    if not tem_certificado():
        return None
    candidatos = [d for d in (e.bloqueado_ate, (e.ultima_consulta_em + INTERVALO_MINIMO) if e.ultima_consulta_em else None) if d]
    proxima = max(candidatos) if candidatos else None
    return proxima if proxima and proxima > datetime.now() else None


def buscar(db: Session, usuario: Usuario | None = None) -> ResultadoBusca:
    """Pergunta à SEFAZ por documentos novos desde o último NSU, lote a lote, até ultNSU = maxNSU."""
    if motivo := pode_buscar(db):
        raise ErroSefaz(motivo)
    e = estado(db)
    cnpj = e.certificado_cnpj or (db.get(Configuracao, 1).cnpj_loja if db.get(Configuracao, 1) else None)
    if not cnpj:
        raise ErroSefaz("CNPJ da loja não encontrado no certificado nem em Configurações > Loja")
    config = db.get(Configuracao, 1)
    uf = config.uf_loja if config else None
    total = ResultadoBusca("?", "")
    try:
        for _ in range(MAX_LOTES_POR_BUSCA):
            xml = envelope(xml_dist_dfe(cnpj, e.ult_nsu, e.ambiente, uf), "nfeDistDFeInteresse", NS_WSDL_DIST)
            resposta = _postar(URL_DISTRIBUICAO[e.ambiente], xml, f"{NS_WSDL_DIST}/nfeDistDFeInteresse")
            r = processar_resposta(db, resposta, usuario)
            e = estado(db)
            total.cstat, total.motivo = r.cstat, r.motivo
            total.novas += r.novas
            total.completadas += r.completadas
            total.ignorados += r.ignorados
            total.notas += r.notas
            if r.cstat != "138" or not e.max_nsu or e.ult_nsu >= e.max_nsu:
                break
    except ErroSefaz as erro:
        db.rollback()
        e = estado(db)
        e.ultima_consulta_em = datetime.now()
        e.erro_conexao = str(erro)[:300]
        db.commit()
        raise
    e.ultimos_documentos = total.novas + total.completadas
    db.commit()
    return total


# ---------------------------------------------------------------- eventos (ciência e manifestação)


def xml_evento(chave: str, cnpj: str, tipo: TipoEvento, sequencia: int, justificativa: str | None, ambiente: int) -> str:
    """envEvento ainda sem assinatura (ela entra em `assinar`, na hora do envio). O cOrgao 91 é o Ambiente Nacional (manifestação do destinatário)."""
    agora = datetime.now().astimezone().isoformat(timespec="seconds")
    id_evento = f"ID{tipo.value}{chave}{sequencia:02d}"
    just = f"<xJust>{justificativa}</xJust>" if justificativa else ""
    return (
        f'<envEvento xmlns="{NS}" versao="1.00"><idLote>1</idLote>'
        f'<evento versao="1.00"><infEvento Id="{id_evento}"><cOrgao>91</cOrgao><tpAmb>{ambiente}</tpAmb>'
        f"<CNPJ>{cnpj}</CNPJ><chNFe>{chave}</chNFe><dhEvento>{agora}</dhEvento><tpEvento>{tipo.value}</tpEvento>"
        f'<nSeqEvento>{sequencia}</nSeqEvento><verEvento>1.00</verEvento><detEvento versao="1.00">'
        f"<descEvento>{DESCRICAO_EVENTO[tipo]}</descEvento>{just}</detEvento></infEvento></evento></envEvento>"
    )


def assinar(xml: str, chave, cert) -> str:
    """Assinatura digital do evento (XMLDSig "enveloped", RSA-SHA1, C14N), como pede o manual da NF-e.

    A assinatura vai dentro de <evento>, logo depois de <infEvento>, e cobre o <infEvento> (Reference URI="#Id")."""
    raiz = etree.fromstring(xml.encode("utf-8"), etree.XMLParser(remove_blank_text=True))
    inf = raiz.find(f".//{{{NS}}}infEvento")
    if inf is None or not inf.get("Id"):
        raise ErroSefaz("Evento sem infEvento para assinar")
    digest = base64.b64encode(hashlib.sha1(etree.tostring(inf, method="c14n")).digest()).decode()

    def no(pai, nome: str, texto: str | None = None, **atributos):
        el = etree.SubElement(pai, f"{{{NS_DSIG}}}{nome}", **atributos)
        el.text = texto
        return el

    assinatura = etree.SubElement(inf.getparent(), f"{{{NS_DSIG}}}Signature", nsmap={None: NS_DSIG})
    info = no(assinatura, "SignedInfo")
    no(info, "CanonicalizationMethod", Algorithm=C14N)
    no(info, "SignatureMethod", Algorithm=f"{NS_DSIG}rsa-sha1")
    ref = no(info, "Reference", URI=f"#{inf.get('Id')}")
    transformacoes = no(ref, "Transforms")
    no(transformacoes, "Transform", Algorithm=f"{NS_DSIG}enveloped-signature")
    no(transformacoes, "Transform", Algorithm=C14N)
    no(ref, "DigestMethod", Algorithm=f"{NS_DSIG}sha1")
    no(ref, "DigestValue", digest)
    valor = chave.sign(etree.tostring(info, method="c14n"), padding.PKCS1v15(), hashes.SHA1())
    no(assinatura, "SignatureValue", base64.b64encode(valor).decode())
    dados_x509 = no(no(assinatura, "KeyInfo"), "X509Data")
    no(dados_x509, "X509Certificate", base64.b64encode(cert.public_bytes(Encoding.DER)).decode())
    return etree.tostring(raiz, encoding="unicode")


def envelope_evento(corpo: str) -> str:
    """Serviços da versão 4.00: o nfeDadosMsg vai direto no Body, sem o elemento do método."""
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<soap12:Envelope xmlns:soap12="http://www.w3.org/2003/05/soap-envelope"><soap12:Body>'
        f'<nfeDadosMsg xmlns="{NS_WSDL_EVENTO}">{corpo}</nfeDadosMsg>'
        "</soap12:Body></soap12:Envelope>"
    )


# Respostas em que vale a pena tentar de novo mais tarde (serviço parado ou fora do ar).
CSTAT_TENTAR_DE_NOVO = {"108", "109"}


def ler_retorno_evento(resposta: bytes) -> tuple[SituacaoEvento, str, str, str | None]:
    """retEnvEvento → (situação, cStat, motivo, protocolo). 135/136 registrado; 573 (já registrado antes) também."""
    try:
        raiz = etree.fromstring(resposta, etree.XMLParser(resolve_entities=False, no_network=True))
    except etree.XMLSyntaxError as e:
        raise ErroSefaz("Resposta da SEFAZ ilegível") from e
    ret = raiz if etree.QName(raiz).localname == "retEnvEvento" else raiz.find(f".//{{{NS}}}retEnvEvento")
    if ret is None:
        raise ErroSefaz("Resposta da SEFAZ sem retEnvEvento")
    cstat = _texto(ret, "n:cStat") or "?"
    motivo = _texto(ret, "n:xMotivo") or ""
    inf = ret.find(f"{{{NS}}}retEvento/{{{NS}}}infEvento")
    if cstat == "128" and inf is not None:  # lote processado: o resultado de verdade está no evento
        cstat = _texto(inf, "n:cStat") or "?"
        motivo = _texto(inf, "n:xMotivo") or motivo
    if cstat in ("135", "136", "573"):
        return SituacaoEvento.REGISTRADO, cstat, motivo, _texto(inf, "n:nProt") if inf is not None else None
    if cstat in CSTAT_TENTAR_DE_NOVO:
        return SituacaoEvento.PENDENTE_ENVIO, cstat, motivo, None
    return SituacaoEvento.REJEITADO, cstat, motivo, None


def _desfazer_na_nota(db: Session, evento: EventoNota) -> None:
    """Evento recusado pela SEFAZ: a nota volta a como estava antes dele."""
    nota = db.get(Nota, evento.nota_id)
    if nota is None:
        return
    if evento.tipo is TipoEvento.CIENCIA:
        nota.manifestacao = Manifestacao.SEM
        nota.ciencia_em = None
        nota.ciencia_automatica = None
        if nota.estado is EstadoNota.BAIXANDO_ITENS:
            nota.estado = EstadoNota.AGUARDANDO_CIENCIA
    elif nota.manifestacao is MANIFESTACAO_DO_EVENTO[evento.tipo]:
        nota.manifestacao = Manifestacao.CIENCIA if nota.ciencia_em else Manifestacao.SEM


def enviar_evento(db: Session, evento: EventoNota) -> None:
    """Assina e manda um evento PENDENTE_ENVIO. Sem certificado ou sem conexão, continua pendente
    (o Pet Agro tenta de novo na busca automática ou no botão "Enviar agora"). Não dá commit."""
    if evento.situacao is not SituacaoEvento.PENDENTE_ENVIO or not evento.xml_enviado:
        return
    if not tem_certificado():
        evento.motivo = "Aguardando o certificado digital para enviar"
        return
    e = estado(db)
    try:
        _, chave, cert = ler_certificado(caminho_certificado().read_bytes(), _senha())
        corpo = assinar(evento.xml_enviado, chave, cert)
        resposta = _postar(URL_EVENTO[e.ambiente], envelope_evento(corpo), f"{NS_WSDL_EVENTO}/nfeRecepcaoEvento")
        situacao, cstat, motivo, protocolo = ler_retorno_evento(resposta)
    except ErroSefaz as erro:
        evento.motivo = f"Não enviado ainda ({erro}). O Pet Agro tenta de novo sozinho."[:255]
        return
    evento.situacao = situacao
    evento.cstat = cstat[:4]
    evento.motivo = motivo[:255]
    evento.protocolo = protocolo
    if situacao is SituacaoEvento.REJEITADO:
        _desfazer_na_nota(db, evento)
        historico.registrar(
            db, TipoHistorico.MANIFESTACAO, f"SEFAZ recusou o evento {evento.tipo.value}: {motivo}"[:255], None,
            entidade="nota", entidade_id=evento.nota_id, depois={"cstat": cstat},
        )


def enviar_pendentes(db: Session) -> int:
    """Tenta de novo todos os eventos que ainda não foram aceitos. Devolve quantos foram registrados. Dá commit."""
    registrados = 0
    for evento in db.scalars(
        select(EventoNota).where(EventoNota.situacao == SituacaoEvento.PENDENTE_ENVIO).order_by(EventoNota.id)
    ):
        enviar_evento(db, evento)
        registrados += evento.situacao is SituacaoEvento.REGISTRADO
    db.commit()
    return registrados


def registrar_evento(
    db: Session, nota: Nota, tipo: TipoEvento, justificativa: str | None, usuario: Usuario | None,
    *, automatico: bool = False,
) -> EventoNota:
    """Grava o evento, atualiza a nota e já tenta enviar (assinado) à SEFAZ. Não dá commit."""
    if not nota.chave:
        raise ErroSefaz("Nota sem chave de acesso não pode ser manifestada")
    e = estado(db)
    cnpj = e.certificado_cnpj or (db.get(Configuracao, 1).cnpj_loja if db.get(Configuracao, 1) else None) or ""
    # A SEFAZ numera os eventos do mesmo tipo na mesma nota: 1, 2, 3...
    anteriores = db.scalar(
        select(func.count(EventoNota.id)).where(EventoNota.nota_id == nota.id, EventoNota.tipo == tipo,
                                                EventoNota.situacao == SituacaoEvento.REGISTRADO)
    ) or 0
    sequencia = anteriores + 1
    xml = xml_evento(nota.chave, cnpj, tipo, sequencia, justificativa, e.ambiente)
    evento = EventoNota(
        nota_id=nota.id, tipo=tipo, sequencia=sequencia, justificativa=justificativa, automatico=automatico,
        situacao=SituacaoEvento.PENDENTE_ENVIO, xml_enviado=xml[:4000], usuario_id=usuario.id if usuario else None,
    )
    db.add(evento)
    agora = datetime.now()
    if tipo is TipoEvento.CIENCIA:
        nota.ciencia_em = agora
        nota.ciencia_automatica = automatico
        if nota.estado is EstadoNota.AGUARDANDO_CIENCIA:
            nota.estado = EstadoNota.BAIXANDO_ITENS
    nota.manifestacao = MANIFESTACAO_DO_EVENTO[tipo]
    nomes = {TipoEvento.CIENCIA: "Ciência", TipoEvento.CONFIRMACAO: "Confirmação da operação",
             TipoEvento.DESCONHECIMENTO: "Desconhecimento da operação", TipoEvento.NAO_REALIZADA: "Operação não realizada"}
    historico.registrar(
        db, TipoHistorico.MANIFESTACAO,
        f"{nomes[tipo]}{' (automática)' if automatico else ''} na {historico.nome_nota(nota)}", usuario,
        entidade="nota", entidade_id=nota.id, depois={"evento": tipo.value, "justificativa": justificativa},
    )
    db.flush()
    enviar_evento(db, evento)
    db.flush()
    return evento
