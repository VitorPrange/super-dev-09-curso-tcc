"""C8 — Vendas restritas: opções, valores das regras, lista CSV e reaplicação."""

import csv
import io
import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from pydantic import BaseModel, StringConstraints
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app.database import DbSession
from app.models import Categoria, Configuracao, Fornecedor, Produto, RegraRestrita
from app.models.enums import OrigemMarcaRestrita, TipoHistorico, TipoRegraRestrita
from app.seguranca import UsuarioAtual, usuario_atual
from app.servicos import historico, restrita

router = APIRouter(
    prefix="/api/restritas", tags=["vendas restritas"], dependencies=[Depends(usuario_atual)]
)

CAMPO_ATIVA = {
    TipoRegraRestrita.NCM: "regra_ncm_ativa",
    TipoRegraRestrita.CATEGORIA: "regra_categoria_ativa",
    TipoRegraRestrita.LISTA: "regra_lista_ativa",
    TipoRegraRestrita.PALAVRA: "regra_palavra_ativa",
    TipoRegraRestrita.FORNECEDOR: "regra_fornecedor_ativa",
}


class ValorSaida(BaseModel):
    id: int
    valor: str
    rotulo: str  # nome da categoria/fornecedor; o próprio valor nos outros


class RegraSaida(BaseModel):
    tipo: TipoRegraRestrita
    ativa: bool
    valores: list[ValorSaida]


class Opcoes(BaseModel):
    mostrar_restritos: bool
    regra_ncm_ativa: bool
    regra_categoria_ativa: bool
    regra_lista_ativa: bool
    regra_palavra_ativa: bool
    regra_fornecedor_ativa: bool


class RestritasSaida(BaseModel):
    opcoes: Opcoes
    regras: list[RegraSaida]
    produtos_restritos: int


class ValorEntrada(BaseModel):
    tipo: TipoRegraRestrita
    valor: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class Previa(BaseModel):
    passam_a_restritos: int
    deixam_de_ser: int


def _config(db: DbSession) -> Configuracao:
    c = db.get(Configuracao, 1)
    assert c is not None
    return c


@router.get("")
def ler(db: DbSession) -> RestritasSaida:
    config = _config(db)
    cats = dict(db.execute(select(Categoria.id, Categoria.nome)).all())
    forns = {i: a or n for i, n, a in db.execute(select(Fornecedor.id, Fornecedor.nome, Fornecedor.apelido))}
    por_tipo: dict[TipoRegraRestrita, list[ValorSaida]] = {t: [] for t in TipoRegraRestrita}
    for r in db.scalars(select(RegraRestrita).order_by(RegraRestrita.valor)):
        rotulo = r.valor
        if r.tipo is TipoRegraRestrita.CATEGORIA:
            rotulo = cats.get(int(r.valor), f"Categoria {r.valor} (removida)")
        elif r.tipo is TipoRegraRestrita.FORNECEDOR:
            rotulo = forns.get(int(r.valor), f"Fornecedor {r.valor} (removido)")
        por_tipo[r.tipo].append(ValorSaida(id=r.id, valor=r.valor, rotulo=rotulo))
    total = db.scalar(select(func.count(Produto.id)).where(Produto.restrita.is_(True))) or 0
    return RestritasSaida(
        opcoes=Opcoes.model_validate(config, from_attributes=True),
        regras=[
            RegraSaida(tipo=t, ativa=getattr(config, CAMPO_ATIVA[t]), valores=por_tipo[t])
            for t in TipoRegraRestrita
        ],
        produtos_restritos=total,
    )


@router.put("/opcoes")
def salvar_opcoes(dados: Opcoes, db: DbSession, usuario: UsuarioAtual) -> RestritasSaida:
    config = _config(db)
    antes = Opcoes.model_validate(config, from_attributes=True).model_dump()
    for campo, valor in dados.model_dump().items():
        setattr(config, campo, valor)
    if antes != dados.model_dump():
        historico.registrar(
            db, TipoHistorico.CONFIGURACAO, "Opções de venda restrita alteradas", usuario,
            entidade="configuracao", entidade_id=1, antes=antes, depois=dados.model_dump(),
        )
    db.commit()
    return ler(db)


def _validar_valor(db: DbSession, tipo: TipoRegraRestrita, valor: str) -> str:
    if tipo is TipoRegraRestrita.NCM:
        ncm = re.sub(r"\D", "", valor)
        if len(ncm) != 8:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Digite o NCM completo, com 8 números (ex.: 3808.93.24)")
        return ncm
    if tipo is TipoRegraRestrita.CATEGORIA:
        if not valor.isdigit() or db.get(Categoria, int(valor)) is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Categoria não encontrada")
    if tipo is TipoRegraRestrita.FORNECEDOR:
        if not valor.isdigit() or db.get(Fornecedor, int(valor)) is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Fornecedor não encontrado")
    return valor


@router.post("/valores", status_code=status.HTTP_201_CREATED)
def adicionar_valor(dados: ValorEntrada, db: DbSession, usuario: UsuarioAtual) -> RestritasSaida:
    valor = _validar_valor(db, dados.tipo, dados.valor)
    db.add(RegraRestrita(tipo=dados.tipo, valor=valor))
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Este valor já está na regra") from None
    historico.registrar(
        db, TipoHistorico.CONFIGURACAO, f"Regra de venda restrita: {dados.tipo} {valor} adicionado",
        usuario, entidade="regra_restrita",
    )
    db.commit()
    return ler(db)


@router.delete("/valores/{valor_id}")
def remover_valor(valor_id: int, db: DbSession, usuario: UsuarioAtual) -> RestritasSaida:
    r = db.get(RegraRestrita, valor_id)
    if r is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Valor não encontrado")
    historico.registrar(
        db, TipoHistorico.CONFIGURACAO, f"Regra de venda restrita: {r.tipo} {r.valor} removido",
        usuario, entidade="regra_restrita",
    )
    db.delete(r)
    db.commit()
    return ler(db)


@router.post("/lista")
async def importar_lista(arquivo: UploadFile, db: DbSession, usuario: UsuarioAtual) -> RestritasSaida:
    """A3: CSV com um código (de barras ou do produto) na primeira coluna de cada
    linha. Substitui a lista anterior. Linhas sem código são ignoradas."""
    bruto = await arquivo.read()
    if len(bruto) > 2 * 1024 * 1024:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Arquivo maior que 2 MB")
    texto = bruto.decode("utf-8-sig", errors="replace")
    separador = ";" if texto.count(";") > texto.count(",") else ","
    codigos = set()
    for n, linha in enumerate(csv.reader(io.StringIO(texto), delimiter=separador)):
        c = linha[0].strip() if linha else ""
        if n == 0 and c and not any(ch.isdigit() for ch in c):
            continue  # cabeçalho ("codigo", "EAN"…)
        if c and re.fullmatch(r"[0-9A-Za-z.\-/]{1,60}", c):
            codigos.add(c)
    if not codigos:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Nenhum código encontrado no arquivo")
    db.execute(delete(RegraRestrita).where(RegraRestrita.tipo == TipoRegraRestrita.LISTA))
    db.add_all(RegraRestrita(tipo=TipoRegraRestrita.LISTA, valor=c) for c in codigos)
    _config(db).regra_lista_ativa = True  # "A3 ligada ao importar um arquivo"
    historico.registrar(
        db, TipoHistorico.CONFIGURACAO,
        f"Lista de venda restrita importada ({len(codigos)} códigos, arquivo {arquivo.filename})",
        usuario, entidade="regra_restrita",
    )
    db.commit()
    return ler(db)


def _comparar(db: DbSession) -> list[tuple]:
    regras = restrita.carregar_regras(db)
    mudancas = []
    for p in restrita.produtos_automaticos(db):
        r = restrita.avaliar_regras(db, p, regras)
        if r.restrita != p.restrita or (r.restrita and r.motivo != p.restrita_motivo):
            mudancas.append((p, r))
    return mudancas


@router.get("/previa")
def previa(db: DbSession) -> Previa:
    """"Reaplicar aos produtos cadastrados?": quantos mudariam com as regras atuais."""
    mudancas = _comparar(db)
    return Previa(
        passam_a_restritos=sum(1 for p, r in mudancas if r.restrita and not p.restrita),
        deixam_de_ser=sum(1 for p, r in mudancas if not r.restrita and p.restrita),
    )


@router.post("/reaplicar")
def reaplicar(db: DbSession, usuario: UsuarioAtual) -> Previa:
    """Reaplica as regras a todos os produtos sem marca manual."""
    mudancas = _comparar(db)
    resultado = Previa(
        passam_a_restritos=sum(1 for p, r in mudancas if r.restrita and not p.restrita),
        deixam_de_ser=sum(1 for p, r in mudancas if not r.restrita and p.restrita),
    )
    for p, r in mudancas:
        p.restrita = r.restrita
        p.restrita_origem = OrigemMarcaRestrita.AUTOMATICA if r.restrita else None
        p.restrita_motivo = r.motivo
    if mudancas:
        historico.registrar(
            db, TipoHistorico.CONFIGURACAO,
            f"Regras de venda restrita reaplicadas: {resultado.passam_a_restritos} marcados, "
            f"{resultado.deixam_de_ser} desmarcados",
            usuario, entidade="regra_restrita",
        )
    db.commit()
    return resultado
