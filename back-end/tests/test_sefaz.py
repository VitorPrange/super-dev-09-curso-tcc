"""Encontro 10: certificado, distribuição DF-e (com respostas de exemplo, sem SEFAZ de verdade),
ciência e manifestação final."""

import base64
import gzip
from datetime import datetime, timedelta

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import BestAvailableEncryption, pkcs12
from cryptography.x509.oid import NameOID
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Configuracao, EventoNota, Nota
from app.servicos import sefaz
from scripts.xml_exemplo import EXEMPLOS, montar

NS = "http://www.portalfiscal.inf.br/nfe"


def pfx(senha: str, validade_dias: int = 365) -> bytes:
    """Certificado A1 de mentira, autoassinado, com o CNPJ no CN como no e-CNPJ."""
    chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nome = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "LOJA TESTE LTDA:12345678000190")])
    agora = datetime.now()
    cert = (
        x509.CertificateBuilder().subject_name(nome).issuer_name(nome).public_key(chave.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(agora - timedelta(days=400))
        .not_valid_after(agora + timedelta(days=validade_dias)).sign(chave, hashes.SHA256())
    )
    return pkcs12.serialize_key_and_certificates(b"teste", chave, cert, None, BestAvailableEncryption(senha.encode()))


@pytest.fixture
def segredos(tmp_path, monkeypatch):
    """Nada de escrever na pasta secrets/ de verdade."""
    monkeypatch.setattr(sefaz, "_pasta_segredos", lambda: tmp_path)
    return tmp_path


def zipado(xml: str) -> str:
    return base64.b64encode(gzip.compress(xml.encode())).decode()


def resposta(cstat: str, docs: list[tuple[str, str, str]] = (), ult: str = "5", maximo: str = "5") -> bytes:
    lote = "".join(f'<docZip NSU="{n.zfill(15)}" schema="{s}">{zipado(x)}</docZip>' for n, s, x in docs)
    corpo = (
        f'<retDistDFeInt xmlns="{NS}" versao="1.01"><tpAmb>2</tpAmb><verAplic>1</verAplic><cStat>{cstat}</cStat>'
        f"<xMotivo>teste</xMotivo><dhResp>2026-12-03T10:00:00-03:00</dhResp><ultNSU>{ult.zfill(15)}</ultNSU>"
        f"<maxNSU>{maximo.zfill(15)}</maxNSU>{'<loteDistDFeInt>' + lote + '</loteDistDFeInt>' if docs else ''}</retDistDFeInt>"
    )
    return (
        '<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"><soap:Body>'
        '<nfeDistDFeInteresseResponse xmlns="http://www.portalfiscal.inf.br/nfe/wsdl/NFeDistribuicaoDFe">'
        f"<nfeDistDFeInteresseResult>{corpo}</nfeDistDFeInteresseResult></nfeDistDFeInteresseResponse>"
        "</soap:Body></soap:Envelope>"
    ).encode()


def resumo(ex) -> str:
    return (
        f'<resNFe xmlns="{NS}" versao="1.01"><chNFe>{ex.chave}</chNFe><CNPJ>{ex.emitente[0]}</CNPJ>'
        f"<xNome>{ex.emitente[1]}</xNome><IE>1</IE><dhEmi>2026-11-20T10:00:00-03:00</dhEmi><tpNF>1</tpNF>"
        f"<vNF>1234.50</vNF><digVal>x</digVal><dhRecbto>2026-11-20T10:01:00-03:00</dhRecbto><nProt>141260000000001</nProt>"
        f"<cSitNFe>1</cSitNFe></resNFe>"
    )


def test_certificado(auth: TestClient, segredos, db: Session):
    s = auth.get("/api/sefaz/status").json()
    assert s["selo"] == "SEM_CERTIFICADO" and not s["pode_buscar"] and s["ambiente"] == "HOMOLOGACAO"
    assert auth.post("/api/sefaz/buscar").status_code == 409

    arquivo = pfx("1234")
    r = auth.post("/api/sefaz/certificado", files={"arquivo": ("loja.pfx", arquivo)}, data={"senha": "errada"})
    assert r.status_code == 422 and "senha" in r.json()["detail"]
    r = auth.post("/api/sefaz/certificado", files={"arquivo": ("loja.pfx", pfx("1234", -1))}, data={"senha": "1234"})
    assert r.status_code == 422 and "vencido" in r.json()["detail"]

    r = auth.post("/api/sefaz/certificado", files={"arquivo": ("loja.pfx", arquivo)}, data={"senha": "1234"})
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["certificado"] and s["certificado_cnpj"] == "12345678000190" and s["certificado_titular"] == "LOJA TESTE LTDA"
    assert s["selo"] == "CONECTADO" and s["pode_buscar"]
    assert (segredos / "certificado.pfx").read_bytes() == arquivo


def test_xml_da_consulta():
    xml = sefaz.xml_dist_dfe("12345678000190", "17", 2)
    assert "<cUFAutor>42</cUFAutor>" in xml  # sem estado na loja: SC
    assert "<cUFAutor>41</cUFAutor>" in sefaz.xml_dist_dfe("12345678000190", "17", 2, "PR")
    assert "<tpAmb>2</tpAmb>" in xml and "<ultNSU>000000000000017</ultNSU>" in xml and 'versao="1.01"' in xml
    ev = sefaz.xml_evento("4" * 44, "12345678000190", sefaz.TipoEvento.CIENCIA, 1, None, 2)
    assert 'Id="ID210210' + "4" * 44 + '01"' in ev and "<cOrgao>91</cOrgao>" in ev


def test_resumo_ciencia_e_xml_completo(auth: TestClient, segredos, db: Session):
    ex = EXEMPLOS[0]
    r = sefaz.processar_resposta(db, resposta("138", [("4", "resNFe_v1.01.xsd", resumo(ex))], ult="4", maximo="4"))
    assert r.novas == 1
    nota = db.get(Nota, r.notas[0])
    assert (nota.estado, nota.origem, nota.valor_total, nota.nsu) == ("AGUARDANDO_CIENCIA", "SEFAZ", 123450, "000000000000004")
    assert sefaz.estado(db).ult_nsu == "000000000000004"
    # o mesmo resumo de novo não duplica
    assert sefaz.processar_resposta(db, resposta("138", [("4", "resNFe_v1.01.xsd", resumo(ex))])).ignorados == 1

    ev = auth.post(f"/api/sefaz/notas/{nota.id}/ciencia")
    assert ev.status_code == 200, ev.text
    assert ev.json()["situacao"] == "PENDENTE_ENVIO"  # sem certificado: fica esperando para enviar
    assert "certificado" in ev.json()["motivo"]
    assert auth.post(f"/api/sefaz/notas/{nota.id}/ciencia").status_code == 409
    db.expire_all()
    assert db.get(Nota, nota.id).estado == "BAIXANDO_ITENS" and db.get(Nota, nota.id).manifestacao == "CIENCIA"

    r = sefaz.processar_resposta(db, resposta("138", [("5", "procNFe_v4.00.xsd", montar(ex))]))
    assert r.completadas == 1
    db.expire_all()
    nota = db.get(Nota, nota.id)
    assert nota.estado == "AGUARDANDO_APROVACAO" and len(nota.itens) == len(ex.itens) and nota.xml

    pend = auth.get("/api/sefaz/manifestacoes/pendentes").json()
    assert [p["nota_id"] for p in pend] == [nota.id] and pend[0]["prazo"]
    assert auth.get("/api/sefaz/status").json()["eventos_pendentes_envio"] == 1


def test_procnfe_direto_e_bloqueio_137(auth: TestClient, segredos, db: Session):
    r = sefaz.processar_resposta(db, resposta("138", [("9", "procNFe_v4.00.xsd", montar(EXEMPLOS[1])),
                                                      ("10", "resEvento_v1.01.xsd", "<resEvento/>")]))
    assert r.novas == 1 and r.ignorados == 1
    assert db.get(Nota, r.notas[0]).origem == "SEFAZ"

    sefaz.processar_resposta(db, resposta("137"))
    auth.post("/api/sefaz/certificado", files={"arquivo": ("loja.pfx", pfx("1"))}, data={"senha": "1"})
    s = auth.get("/api/sefaz/status").json()
    assert s["selo"] == "AGUARDANDO" and not s["pode_buscar"] and "1 por hora" in s["motivo_espera"]
    assert s["ultimo_resultado"] == "nenhum documento novo"
    assert auth.post("/api/sefaz/buscar").status_code == 429


def test_busca_lote_a_lote(auth: TestClient, segredos, db: Session, monkeypatch):
    auth.post("/api/sefaz/certificado", files={"arquivo": ("loja.pfx", pfx("1"))}, data={"senha": "1"})
    pedidos = []
    respostas = [resposta("138", [("1", "resNFe_v1.01.xsd", resumo(EXEMPLOS[2]))], ult="1", maximo="2"),
                 resposta("138", [("2", "resNFe_v1.01.xsd", resumo(EXEMPLOS[3]))], ult="2", maximo="2")]

    def falso(url, xml, acao):
        pedidos.append(xml)
        return respostas.pop(0)

    monkeypatch.setattr(sefaz, "_postar", falso)
    r = auth.post("/api/sefaz/buscar")
    assert r.status_code == 200, r.text
    assert r.json()["novas"] == 2 and len(pedidos) == 2
    assert "<ultNSU>000000000000000</ultNSU>" in pedidos[0] and "<ultNSU>000000000000001</ultNSU>" in pedidos[1]

    def sem_rede(url, xml, acao):
        raise sefaz.ErroSefaz("Sem conexão com a SEFAZ: ConnectTimeout")

    monkeypatch.setattr(sefaz, "_postar", sem_rede)
    sefaz.estado(db).ultima_consulta_em = None
    db.commit()
    r = auth.post("/api/sefaz/buscar")
    assert r.status_code == 502
    assert auth.get("/api/sefaz/status").json()["selo"] == "SEM_CONEXAO"


def test_ciencia_automatica(auth: TestClient, segredos, db: Session):
    db.get(Configuracao, 1).modo_ciencia = "AUTOMATICA"
    db.commit()
    r = sefaz.processar_resposta(db, resposta("138", [("3", "resNFe_v1.01.xsd", resumo(EXEMPLOS[4]))]))
    nota = db.get(Nota, r.notas[0])
    assert nota.estado == "BAIXANDO_ITENS" and nota.ciencia_automatica
    assert db.scalar(select(EventoNota).where(EventoNota.nota_id == nota.id)).automatico


def test_manifestacao_final(auth: TestClient, db: Session):
    from tests.test_analise import importar

    nota = importar(auth, 0)  # import manual: sem ciência, mas pode manifestar
    url = f"/api/sefaz/notas/{nota}/manifestacao"
    assert auth.post(url, json={"tipo": "NAO_REALIZADA"}).status_code == 422
    assert auth.post(url, json={"tipo": "NAO_REALIZADA", "justificativa": "curta"}).status_code == 422
    r = auth.post(url, json={"tipo": "CONFIRMACAO"})
    assert r.status_code == 200 and r.json()["tipo"] == "210200"
    assert auth.post(url, json={"tipo": "DESCONHECIMENTO"}).status_code == 409
    db.expire_all()
    assert db.get(Nota, nota).manifestacao == "CONFIRMADA"
    assert len(auth.get(f"/api/sefaz/notas/{nota}/eventos").json()) == 1
    assert auth.get("/api/historico", params={"tipo": "MANIFESTACAO"}).json()["total"] == 1

    r = auth.put("/api/sefaz/config", json={"modo_ciencia": "AUTOMATICA", "dias_lembrete_manifestacao": 20})
    assert r.json()["modo_ciencia"] == "AUTOMATICA" and r.json()["dias_lembrete_manifestacao"] == 20


def chave_e_cert(senha: str = "1"):
    return sefaz.ler_certificado(pfx(senha), senha)[1:]


def test_assinatura_do_evento_confere():
    """Confere a assinatura do jeito que a SEFAZ confere: refaz o resumo do infEvento e valida com a chave pública."""
    from cryptography.hazmat.primitives.asymmetric import padding
    from lxml import etree
    import hashlib

    chave, cert = chave_e_cert()
    xml = sefaz.xml_evento("4" * 44, "12345678000190", sefaz.TipoEvento.CIENCIA, 1, None, 2)
    assinado = sefaz.assinar(xml, chave, cert)
    raiz = etree.fromstring(assinado.encode())
    ds = "http://www.w3.org/2000/09/xmldsig#"
    evento = raiz.find(f"{{{NS}}}evento")
    assert [etree.QName(f).localname for f in evento] == ["infEvento", "Signature"]
    inf = evento.find(f"{{{NS}}}infEvento")
    info = evento.find(f"{{{ds}}}Signature/{{{ds}}}SignedInfo")
    assert info.find(f"{{{ds}}}Reference").get("URI") == "#" + inf.get("Id")
    resumo_calc = base64.b64encode(hashlib.sha1(etree.tostring(inf, method="c14n")).digest()).decode()
    assert info.findtext(f".//{{{ds}}}DigestValue") == resumo_calc
    valor = base64.b64decode(evento.findtext(f"{{{ds}}}Signature/{{{ds}}}SignatureValue"))
    certificado = x509.load_der_x509_certificate(base64.b64decode(evento.findtext(f".//{{{ds}}}X509Certificate")))
    certificado.public_key().verify(valor, etree.tostring(info, method="c14n"), padding.PKCS1v15(), hashes.SHA1())
    # mexer no evento depois de assinado quebra a assinatura
    inf.find(f"{{{NS}}}tpAmb").text = "1"
    assert base64.b64encode(hashlib.sha1(etree.tostring(inf, method="c14n")).digest()).decode() != resumo_calc


def retorno_evento(cstat: str, motivo: str = "Evento registrado e vinculado a NF-e", lote: str = "128") -> bytes:
    return (
        '<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"><soap:Body>'
        '<nfeResultMsg xmlns="http://www.portalfiscal.inf.br/nfe/wsdl/NFeRecepcaoEvento4">'
        f'<retEnvEvento xmlns="{NS}" versao="1.00"><idLote>1</idLote><tpAmb>2</tpAmb><cOrgao>91</cOrgao>'
        f"<cStat>{lote}</cStat><xMotivo>Lote de evento processado</xMotivo>"
        f'<retEvento versao="1.00"><infEvento><tpAmb>2</tpAmb><cOrgao>91</cOrgao><cStat>{cstat}</cStat>'
        f"<xMotivo>{motivo}</xMotivo><nProt>891260000000001</nProt></infEvento></retEvento>"
        "</retEnvEvento></nfeResultMsg></soap:Body></soap:Envelope>"
    ).encode()


def test_ciencia_enviada_assinada(auth: TestClient, segredos, db: Session, monkeypatch):
    auth.post("/api/sefaz/certificado", files={"arquivo": ("loja.pfx", pfx("1"))}, data={"senha": "1"})
    r = sefaz.processar_resposta(db, resposta("138", [("4", "resNFe_v1.01.xsd", resumo(EXEMPLOS[5]))]))
    nota = r.notas[0]
    enviados = []

    def falso(url, xml, acao):
        enviados.append((url, xml, acao))
        return retorno_evento("135")

    monkeypatch.setattr(sefaz, "_postar", falso)
    ev = auth.post(f"/api/sefaz/notas/{nota}/ciencia").json()
    assert ev["situacao"] == "REGISTRADO" and ev["protocolo"] == "891260000000001"
    url, xml, acao = enviados[0]
    assert "NFeRecepcaoEvento4" in url and acao.endswith("/nfeRecepcaoEvento")
    assert "<SignatureValue>" in xml and "<tpEvento>210210</tpEvento>" in xml

    # recusado pela SEFAZ: o evento fica REJEITADO e a nota volta a esperar ciência
    nota2 = sefaz.processar_resposta(db, resposta("138", [("5", "resNFe_v1.01.xsd", resumo(EXEMPLOS[6]))])).notas[0]
    monkeypatch.setattr(sefaz, "_postar", lambda url, xml, acao: retorno_evento("650", "Rejeicao: teste"))
    ev = auth.post(f"/api/sefaz/notas/{nota2}/ciencia").json()
    assert ev["situacao"] == "REJEITADO" and "Rejeicao" in ev["motivo"]
    db.expire_all()
    assert db.get(Nota, nota2).estado == "AGUARDANDO_CIENCIA" and db.get(Nota, nota2).manifestacao == "SEM"


def test_sem_conexao_fica_pendente_e_reenvia(auth: TestClient, segredos, db: Session, monkeypatch):
    from tests.test_analise import importar

    auth.post("/api/sefaz/certificado", files={"arquivo": ("loja.pfx", pfx("1"))}, data={"senha": "1"})
    nota = importar(auth, 1)

    def sem_rede(url, xml, acao):
        raise sefaz.ErroSefaz("Sem conexão com a SEFAZ: ConnectTimeout")

    monkeypatch.setattr(sefaz, "_postar", sem_rede)
    ev = auth.post(f"/api/sefaz/notas/{nota}/manifestacao", json={"tipo": "CONFIRMACAO"}).json()
    assert ev["situacao"] == "PENDENTE_ENVIO" and "tenta de novo" in ev["motivo"]

    monkeypatch.setattr(sefaz, "_postar", lambda url, xml, acao: retorno_evento("135"))
    r = auth.post("/api/sefaz/eventos/enviar")
    assert r.json() == {"registrados": 1, "pendentes": 0}
    assert auth.get(f"/api/sefaz/notas/{nota}/eventos").json()[0]["situacao"] == "REGISTRADO"


def test_nota_cancelada_pelo_fornecedor(auth: TestClient, segredos, db: Session):
    ex = EXEMPLOS[7]
    nota = sefaz.processar_resposta(db, resposta("138", [("3", "procNFe_v4.00.xsd", montar(ex))])).notas[0]
    cancelamento = (
        f'<resEvento xmlns="{NS}" versao="1.01"><cOrgao>42</cOrgao><CNPJ>{ex.emitente[0]}</CNPJ>'
        f"<chNFe>{ex.chave}</chNFe><dhEvento>2026-12-03T10:00:00-03:00</dhEvento><tpEvento>110111</tpEvento>"
        f"<nSeqEvento>1</nSeqEvento><xEvento>Cancelamento</xEvento><dhRecbto>2026-12-03T10:00:01-03:00</dhRecbto>"
        f"<nProt>1</nProt></resEvento>"
    )
    r = sefaz.processar_resposta(db, resposta("138", [("4", "resEvento_v1.01.xsd", cancelamento)]))
    assert r.canceladas == 1
    db.expire_all()
    n = db.get(Nota, nota)
    assert n.cancelada_em is not None and n.estado == "AGUARDANDO_APROVACAO"  # nada muda sozinho
    assert auth.get(f"/api/notas/{nota}").json()["cancelada_em"]
    avisos = auth.get("/api/avisos").json()["itens"]
    assert any(a["tipo"] == "NOTA_CANCELADA" for a in avisos)
    # o mesmo aviso de novo não conta duas vezes
    assert sefaz.processar_resposta(db, resposta("138", [("5", "resEvento_v1.01.xsd", cancelamento)])).canceladas == 0
