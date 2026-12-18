"""Enche o sistema com os produtos da planilha de mercadorias (.xlsx exportado do sistema anterior da loja).

Só acrescenta: produto que já existe (mesmo código de barras ou, sem código, mesmo nome) fica como está. Por isso pode
rodar de novo. Nada aqui dá commit: quem chama decide, então ou entra tudo, ou nada.

A planilha tem preço de custo e estoque reais, e o repositório é público: ela fica só na pasta de dados, fora do git."""

import io
import re
import zipfile
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from lxml import etree
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.caminhos import PASTA_DADOS
from app.models import Categoria, Produto, Usuario
from app.models.enums import OrigemPreco, TipoHistorico, TipoMovimento
from app.schemas.produto import ProdutoEntrada
from app.servicos import estoque, gtin, historico, restrita

ARQUIVO = PASTA_DADOS / "demonstracao" / "mercadorias.xlsx"

PRIMEIRA_LINHA = 3  # 1: nomes das colunas; 2: explicação de cada coluna
COLUNAS = ("codigo", "descrição", "gtin/ean", "embalagem", "ncm", "preço", "exportar p/ balança", "custo unitário", "estoque", "grupo",
           "estoque mínimo")
TAMANHO_MAXIMO = 100 * 1024 * 1024  # depois de descompactar
_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


class ErroPlanilha(Exception):
    """Mensagem pronta para a tela."""


@dataclass
class Resumo:
    criados: int = 0
    ja_existiam: int = 0
    ignorados: int = 0  # linha sem nome ou com valor que o cadastro não aceita


def _xml(pacote: zipfile.ZipFile, nome: str) -> Any:
    return etree.fromstring(pacote.read(nome), etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False))


def ler(conteudo: bytes) -> list[dict[str, str]]:
    """As linhas da primeira aba, por nome de coluna. Um .xlsx é um .zip com XML dentro: não precisa de outra biblioteca."""
    try:
        with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
            if sum(i.file_size for i in z.infolist()) > TAMANHO_MAXIMO:
                raise ErroPlanilha("A planilha é grande demais.")
            # Os textos ficam numa lista à parte, e a célula guarda só a posição.
            textos = []
            if "xl/sharedStrings.xml" in z.namelist():
                textos = ["".join(t.text or "" for t in si.iter(f"{_NS}t")) for si in _xml(z, "xl/sharedStrings.xml")]
            linhas = {}
            for linha in _xml(z, "xl/worksheets/sheet1.xml").iter(f"{_NS}row"):
                celulas = {}
                for c in linha.iter(f"{_NS}c"):
                    valor = c.findtext(f"{_NS}v")
                    if c.get("t") == "s" and valor is not None:
                        valor = textos[int(valor)]
                    elif c.get("t") == "inlineStr":
                        valor = "".join(t.text or "" for t in c.iter(f"{_NS}t"))
                    if valor and valor.strip():
                        celulas[c.get("r").rstrip("0123456789")] = valor.strip()
                linhas[int(linha.get("r"))] = celulas
    except (zipfile.BadZipFile, KeyError, etree.XMLSyntaxError, ValueError, IndexError, TypeError, AttributeError) as e:
        raise ErroPlanilha("Não consegui ler o arquivo. Ele precisa ser a planilha de mercadorias em .xlsx.") from e

    letra_de: dict[str, str] = {}
    for letra, nome in linhas.get(1, {}).items():
        letra_de.setdefault(nome.lower(), letra)
    if faltando := [c for c in COLUNAS if c not in letra_de]:
        raise ErroPlanilha(f"Esta não parece a planilha de mercadorias: falta a coluna \"{faltando[0]}\".")
    return [
        {c: celulas.get(letra_de[c], "") for c in COLUNAS}
        for numero, celulas in sorted(linhas.items()) if numero >= PRIMEIRA_LINHA and celulas
    ]


def _numero(texto: str, casas: str) -> Decimal:
    return Decimal(texto or "0").quantize(Decimal(casas), rounding=ROUND_HALF_UP)


def _entrada(linha: dict[str, str], categoria_id: int) -> ProdutoEntrada:
    """Passa pelas mesmas regras da tela "Novo produto"."""
    # O sistema anterior grudou o texto de impostos do cupom em alguns nomes: "AREIA 3KG Trib. Aprox. (Fed: …".
    nome = re.sub(r"\s+", " ", re.sub(r"\s*Trib\. Aprox\..*", "", linha["descrição"], flags=re.DOTALL))
    codigo, ean = linha["codigo"], linha["gtin/ean"]
    na_balanca = linha["exportar p/ balança"].upper() == "T" and codigo.isdecimal() and 1 <= int(codigo) <= 9999
    return ProdutoEntrada(
        nome=nome,
        categoria_id=categoria_id,
        unidade_venda=linha["embalagem"] or "UN",
        preco_venda=int(_numero(linha["preço"], "0.01") * 100),
        estoque_minimo=max(_numero(linha["estoque mínimo"], "0.001"), Decimal(0)),
        estoque_inicial=max(_numero(linha["estoque"], "0.001"), Decimal(0)),  # saldo negativo no sistema anterior vira zero
        codigo_barras=ean if gtin.valido(ean) else None,
        codigo_balanca=int(codigo) if na_balanca else None,
        ncm=linha["ncm"] if re.fullmatch(r"[0-9]{8}", linha["ncm"]) else None,
    )


def popular(db: Session, conteudo: bytes, usuario: Usuario | None) -> Resumo:
    linhas = ler(conteudo)
    resumo = Resumo()
    categorias = {restrita.normalizar(c.nome): c.id for c in db.scalars(select(Categoria))}
    codigos = set(db.scalars(select(Produto.codigo_barras).where(Produto.codigo_barras.is_not(None))))
    da_balanca = set(db.scalars(select(Produto.codigo_balanca).where(Produto.codigo_balanca.is_not(None))))
    nomes = {restrita.normalizar(n) for n in db.scalars(select(Produto.nome))}  # só os de antes: a planilha repete alguns
    regras = restrita.carregar_regras(db)

    novos: list[tuple[Produto, ProdutoEntrada, Decimal | None]] = []
    for linha in linhas:
        grupo = (linha["grupo"] or "GERAL").upper()[:60]
        try:
            dados = _entrada(linha, categorias.get(restrita.normalizar(grupo), 0))
            custo = _numero(linha["custo unitário"], "0.0001")
        except (ValidationError, InvalidOperation):
            resumo.ignorados += 1
            continue
        if dados.codigo_barras in codigos if dados.codigo_barras else restrita.normalizar(dados.nome) in nomes:
            resumo.ja_existiam += 1
            continue
        if not dados.categoria_id:
            categoria = Categoria(nome=grupo)
            db.add(categoria)
            db.flush()
            dados.categoria_id = categorias[restrita.normalizar(grupo)] = categoria.id
        if dados.codigo_balanca in da_balanca:
            dados.codigo_balanca = None
        codigos.add(dados.codigo_barras)
        da_balanca.add(dados.codigo_balanca)
        produto = Produto(
            nome=dados.nome, categoria_id=dados.categoria_id, unidade_venda=dados.unidade_venda, preco_venda=dados.preco_venda,
            ultimo_custo=custo if custo > 0 else None, estoque_atual=Decimal(0), estoque_minimo=dados.estoque_minimo,
            codigo_barras=dados.codigo_barras, codigo_balanca=dados.codigo_balanca, ncm=dados.ncm, ativo=True,
        )
        restrita.aplicar_marca(db, produto, restrita.MarcaRestrita.AUTO, regras)
        novos.append((produto, dados, produto.ultimo_custo))

    db.add_all(p for p, _, _ in novos)
    db.flush()
    for produto, dados, custo in novos:
        historico.mudar_preco(db, produto, dados.preco_venda, OrigemPreco.CADASTRO, usuario, custo=custo, cadastro=True)
        if dados.estoque_inicial > 0:
            estoque.movimentar(
                db, produto, TipoMovimento.SALDO_INICIAL, dados.estoque_inicial, usuario, observacao="Planilha de mercadorias",
            )
    resumo.criados = len(novos)
    if novos:  # um registro só: um por produto esconderia o resto do histórico
        historico.registrar(
            db, TipoHistorico.CADASTRO_PRODUTO, f"{len(novos)} produtos cadastrados pela planilha de mercadorias", usuario,
        )
    db.flush()
    return resumo
