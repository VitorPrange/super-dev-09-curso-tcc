"""Leitura do XML da NF-e (modelo 55), sem tocar no banco.

Caminhos usados (namespace http://www.portalfiscal.inf.br/nfe):
  NFe/infNFe/@Id ............ "NFe" + chave de 44 dígitos
  infNFe/ide ................ mod, serie, nNF, dhEmi (ou dEmi, versões antigas)
  infNFe/emit ............... CNPJ ou CPF, xNome, xFant
  infNFe/dest ............... CNPJ ou CPF
  infNFe/det[@nItem]/prod ... cProd, cEAN, xProd, NCM, CFOP, uCom, qCom, vUnCom, vProd,
                              cEANTrib, uTrib, qTrib, vUnTrib, vFrete, vSeg, vDesc
  infNFe/total/ICMSTot ...... vNF, vProd
  infNFe/cobr/dup ........... nDup, dVenc, vDup (grupo opcional)
  nfeProc/protNFe/infProt ... chNFe, dhRecbto, nProt, cStat

PLACEHOLDER (dúvida 13): ide, emit e dest ainda precisam ser conferidos no
layout oficial (Manual de Orientação do Contribuinte). Os de det/prod, total e
cobr já foram conferidos no TCC 1.
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from lxml import etree

NS = "http://www.portalfiscal.inf.br/nfe"
N = {"n": NS}
TAMANHO_MAXIMO = 5 * 1024 * 1024  # 5 MB por arquivo

# Sem DTD, sem entidades externas, sem rede: protege contra XXE e "billion laughs".
_PARSER = etree.XMLParser(
    resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False, remove_comments=True
)


class ErroLeitura(Exception):
    def __init__(self, codigo: str, mensagem: str, detalhe: str = ""):
        super().__init__(mensagem)
        self.codigo = codigo  # NAO_XML, NAO_NFE, SEM_ITENS (ErroNota)
        self.mensagem = mensagem
        self.detalhe = detalhe


@dataclass
class ItemLido:
    n_item: int
    c_prod: str
    c_ean: str | None
    x_prod: str
    ncm: str | None
    cfop: str | None
    u_com: str
    q_com: Decimal
    v_un_com: Decimal
    v_prod: int
    c_ean_trib: str | None = None
    u_trib: str | None = None
    q_trib: Decimal | None = None
    v_un_trib: Decimal | None = None
    v_frete: int | None = None
    v_seg: int | None = None
    v_desc: int | None = None


@dataclass
class DuplicataLida:
    numero: str | None
    vencimento: date
    valor: int


@dataclass
class NFeLida:
    chave: str
    numero: str | None
    serie: str | None
    emitida_em: datetime | None
    emitente_documento: str | None
    emitente_nome: str | None
    destinatario_documento: str | None
    valor_total: int | None
    valor_produtos: int | None
    autorizada_em: datetime | None = None
    protocolo: str | None = None
    itens: list[ItemLido] = field(default_factory=list)
    duplicatas: list[DuplicataLida] = field(default_factory=list)


def formatar_documento(numero: str) -> str:
    """CNPJ ou CPF com pontuação, para as mensagens da tela."""
    n = numero
    if len(n) == 14:
        return f"{n[:2]}.{n[2:5]}.{n[5:8]}/{n[8:12]}-{n[12:]}"
    return f"{n[:3]}.{n[3:6]}.{n[6:9]}-{n[9:]}" if len(n) == 11 else n


def centavos(texto: str | None) -> int | None:
    """"129.90" → 12990. Arredonda meio centavo para cima (valores da NF-e têm 2 casas)."""
    if texto is None or not texto.strip():
        return None
    try:
        return int((Decimal(texto.strip()) * 100).quantize(Decimal("1"), rounding="ROUND_HALF_UP"))
    except InvalidOperation:
        raise ErroLeitura("NAO_NFE", "Este arquivo não parece ser uma NF-e", f"Valor inválido: {texto!r}") from None


def _decimal(texto: str | None) -> Decimal | None:
    if texto is None or not texto.strip():
        return None
    try:
        return Decimal(texto.strip())
    except InvalidOperation:
        raise ErroLeitura("NAO_NFE", "Este arquivo não parece ser uma NF-e", f"Número inválido: {texto!r}") from None


def _data_hora(texto: str | None) -> datetime | None:
    """dhEmi vem com fuso ("2026-11-24T10:15:00-03:00"); guardamos a hora local sem fuso."""
    if not texto:
        return None
    try:
        valor = datetime.fromisoformat(texto.strip())
    except ValueError:
        try:
            return datetime.combine(date.fromisoformat(texto.strip()[:10]), datetime.min.time())
        except ValueError:
            return None
    return valor.replace(tzinfo=None)


def _texto(no: etree._Element | None, caminho: str) -> str | None:
    if no is None:
        return None
    achado = no.find(caminho, N)
    if achado is None or achado.text is None:
        return None
    return achado.text.strip() or None


def _gtin(texto: str | None) -> str | None:
    """cEAN vazio ou "SEM GTIN" não é código de barras (mapa 3.5)."""
    if not texto or texto.upper() == "SEM GTIN" or not texto.isdigit():
        return None
    return texto


def ler(conteudo: bytes) -> NFeLida:
    if len(conteudo) > TAMANHO_MAXIMO:
        raise ErroLeitura("NAO_XML", "O arquivo não é um XML válido", "Arquivo maior que 5 MB")
    try:
        raiz = etree.fromstring(conteudo, _PARSER)
    except etree.XMLSyntaxError as erro:
        raise ErroLeitura("NAO_XML", "O arquivo não é um XML válido", str(erro)) from None

    inf = raiz.find(".//n:infNFe", N)
    if inf is None:
        raise ErroLeitura(
            "NAO_NFE", "Este arquivo não parece ser uma NF-e",
            f"Não achei infNFe no namespace {NS} (raiz: {raiz.tag})",
        )

    id_ = (inf.get("Id") or "").strip()
    chave = id_[3:] if id_.startswith("NFe") else ""
    if len(chave) != 44 or not chave.isdigit():
        raise ErroLeitura("NAO_NFE", "Este arquivo não parece ser uma NF-e", f"Chave inválida em Id={id_!r}")

    ide = inf.find("n:ide", N)
    modelo = _texto(ide, "n:mod")
    if modelo and modelo != "55":
        raise ErroLeitura(
            "NAO_NFE", "Este arquivo não parece ser uma NF-e",
            f"Modelo {modelo} (o sistema lê só NF-e modelo 55)",
        )
    emit = inf.find("n:emit", N)
    dest = inf.find("n:dest", N)
    tot = inf.find("n:total/n:ICMSTot", N)

    itens: list[ItemLido] = []
    for det in inf.findall("n:det", N):
        prod = det.find("n:prod", N)
        if prod is None:
            continue
        q_com = _decimal(_texto(prod, "n:qCom"))
        v_un = _decimal(_texto(prod, "n:vUnCom"))
        v_prod = centavos(_texto(prod, "n:vProd"))
        c_prod = _texto(prod, "n:cProd")
        x_prod = _texto(prod, "n:xProd")
        if None in (q_com, v_un, v_prod, c_prod, x_prod):
            raise ErroLeitura(
                "NAO_NFE", "Este arquivo não parece ser uma NF-e",
                f"Item {det.get('nItem')} sem cProd, xProd, qCom, vUnCom ou vProd",
            )
        itens.append(
            ItemLido(
                n_item=int(det.get("nItem") or len(itens) + 1),
                c_prod=c_prod[:60],
                c_ean=_gtin(_texto(prod, "n:cEAN")),
                x_prod=x_prod[:120],
                ncm=_texto(prod, "n:NCM"),
                cfop=_texto(prod, "n:CFOP"),
                u_com=(_texto(prod, "n:uCom") or "UN")[:6],
                q_com=q_com,
                v_un_com=v_un,
                v_prod=v_prod,
                c_ean_trib=_gtin(_texto(prod, "n:cEANTrib")),
                u_trib=(_texto(prod, "n:uTrib") or None),
                q_trib=_decimal(_texto(prod, "n:qTrib")),
                v_un_trib=_decimal(_texto(prod, "n:vUnTrib")),
                v_frete=centavos(_texto(prod, "n:vFrete")),
                v_seg=centavos(_texto(prod, "n:vSeg")),
                v_desc=centavos(_texto(prod, "n:vDesc")),
            )
        )
    if not itens:
        raise ErroLeitura("SEM_ITENS", "A nota não tem itens")

    duplicatas = []
    for dup in inf.findall("n:cobr/n:dup", N):
        venc = _texto(dup, "n:dVenc")
        valor = centavos(_texto(dup, "n:vDup"))
        if venc and valor is not None:
            try:
                duplicatas.append(DuplicataLida(_texto(dup, "n:nDup"), date.fromisoformat(venc), valor))
            except ValueError:
                pass

    prot = raiz.find(".//n:protNFe/n:infProt", N)
    return NFeLida(
        chave=chave,
        numero=_texto(ide, "n:nNF"),
        serie=_texto(ide, "n:serie"),
        emitida_em=_data_hora(_texto(ide, "n:dhEmi") or _texto(ide, "n:dEmi")),
        emitente_documento=_texto(emit, "n:CNPJ") or _texto(emit, "n:CPF"),
        emitente_nome=(_texto(emit, "n:xNome") or "")[:120] or None,
        destinatario_documento=_texto(dest, "n:CNPJ") or _texto(dest, "n:CPF"),
        valor_total=centavos(_texto(tot, "n:vNF")),
        valor_produtos=centavos(_texto(tot, "n:vProd")),
        autorizada_em=_data_hora(_texto(prot, "n:dhRecbto")),
        protocolo=_texto(prot, "n:nProt"),
        itens=itens,
        duplicatas=duplicatas,
    )
