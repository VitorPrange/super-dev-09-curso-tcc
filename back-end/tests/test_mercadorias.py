"""Popular o sistema com a planilha de mercadorias. Planilha montada aqui: a de verdade não vai para o git."""

import io
import zipfile
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Categoria, MovimentoEstoque, Produto
from app.servicos import mercadorias

CABECALHO = list(mercadorias.COLUNAS)
NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
TRIB = " Trib. Aprox. (Fed: R$ 1,62. Est: R$ 1,62. ). Fonte: IBPT"
LINHAS = [
    # codigo, descrição, ean, embalagem, ncm, preço, balança, custo, estoque, grupo, mínimo
    ["1", "Ração a granel", "", "KG", "23099010", "25.1", "T", "14.310667", "321.061", "RAÇÃO CACHORRO", "0"],
    ["2", "Areia 3KG" + TRIB, "7891000100103", "UN", "23099010", "223.1421", "F", "0", "-4", "AREIA", "0"],
    ["3", "Faca", "", "UN", "82119100", "10", "F", "5", "1", "PESCA", "0"],
    ["4", "Faca", "", "UN", "82119100", "12", "F", "6", "1", "PESCA", "0"],
    ["5", "", "", "UN", "82119100", "12", "F", "6", "1", "PESCA", "0"],
    ["6", "Preço errado", "", "UN", "82119100", "abc", "F", "6", "1", "PESCA", "0"],
]


def planilha(linhas: list[list[str]], cabecalho: list[str] = CABECALHO) -> bytes:
    xml = ""
    for n, linha in enumerate([cabecalho, ["explicação"] * len(cabecalho), *linhas], 1):
        celulas = "".join(
            f'<c r="{chr(65 + i)}{n}" t="inlineStr"><is><t>{escape(v)}</t></is></c>' for i, v in enumerate(linha) if v
        )
        xml += f'<row r="{n}">{celulas}</row>'
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {NS}><sheetData>{xml}</sheetData></worksheet>")
    return saida.getvalue()


@pytest.fixture(autouse=True)
def pasta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(mercadorias, "ARQUIVO", tmp_path / "demonstracao" / "mercadorias.xlsx")
    return tmp_path


def enviar(auth: TestClient, conteudo: bytes):
    return auth.post("/api/sistema/demonstracao", files={"arquivo": ("m.xlsx", conteudo)})


def test_popular_e_repetir_sem_duplicar(auth: TestClient, db: Session):
    assert auth.get("/api/sistema/demonstracao").json() == {"tem_planilha": False}
    assert auth.post("/api/sistema/demonstracao").status_code == 404

    r = enviar(auth, planilha(LINHAS))
    assert r.status_code == 200, r.text
    assert r.json() == {"criados": 4, "ja_existiam": 0, "ignorados": 2}

    racao = db.scalar(select(Produto).where(Produto.nome == "RAÇÃO A GRANEL"))
    assert (racao.preco_venda, racao.ultimo_custo, racao.estoque_atual, racao.codigo_balanca, racao.unidade_venda) == (
        2510, Decimal("14.3107"), Decimal("321.061"), 1, "KG")
    assert racao.categoria.nome == "RAÇÃO CACHORRO"
    areia = db.scalar(select(Produto).where(Produto.codigo_barras == "7891000100103"))
    assert (areia.nome, areia.preco_venda, areia.ultimo_custo, areia.estoque_atual) == ("AREIA 3KG", 22314, None, 0)
    saldos = select(func.count()).select_from(MovimentoEstoque).where(MovimentoEstoque.produto_id == racao.id)
    assert db.scalar(saldos) == 1

    # A planilha ficou guardada: da segunda vez basta o clique.
    assert auth.get("/api/sistema/demonstracao").json() == {"tem_planilha": True}
    assert auth.post("/api/sistema/demonstracao").json() == {"criados": 0, "ja_existiam": 4, "ignorados": 2}


def test_nao_mexe_no_que_existe(auth: TestClient, db: Session):
    categoria = Categoria(nome="AREIA")
    db.add(categoria)
    db.flush()
    db.add(Produto(nome="MINHA AREIA", categoria_id=categoria.id, preco_venda=1, codigo_barras="7891000100103", codigo_balanca=1))
    db.flush()
    assert enviar(auth, planilha(LINHAS)).json()["ja_existiam"] == 1
    assert db.scalar(select(Produto.preco_venda).where(Produto.nome == "MINHA AREIA")) == 1
    assert db.scalar(select(Produto.codigo_balanca).where(Produto.nome == "RAÇÃO A GRANEL")) is None  # já era de outro
    assert db.scalar(select(func.count()).select_from(Categoria).where(Categoria.nome == "AREIA")) == 1


@pytest.mark.parametrize("conteudo", [b"isto nao e xlsx", planilha([], ["outra", "coisa"])])
def test_arquivo_errado(auth: TestClient, conteudo: bytes):
    r = enviar(auth, conteudo)
    assert r.status_code == 422 and "planilha de mercadorias" in r.json()["detail"]
    assert not mercadorias.ARQUIVO.exists()


def test_pede_login(client: TestClient):
    assert client.post("/api/sistema/demonstracao").status_code == 401
