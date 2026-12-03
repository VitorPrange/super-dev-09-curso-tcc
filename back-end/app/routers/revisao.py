"""Revisão da nota: etapa 2 (análise e menu ⋯ do item, N8) e, no encontro 6,
etapa 3 (decisões, rascunho, aplicar, rejeitar)."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.database import DbSession
from app.models import Configuracao, Nota, RascunhoNota
from app.models.enums import EstadoNota, TipoHistorico
from app.schemas.revisao import (
    AcaoPreco,
    AnaliseSaida,
    Contadores,
    ItemAnaliseSaida,
    MargemNota,
    ProdutoCasado,
)
from app.seguranca import UsuarioAtual, usuario_atual
from app.servicos import historico, restrita
from app.servicos.analise import Analise, ItemAnalisado, analisar, carregar_nota
from app.servicos.preco import EstadoItem

router = APIRouter(prefix="/api/notas", tags=["revisão da nota"], dependencies=[Depends(usuario_atual)])

EM_REVISAO = (EstadoNota.AGUARDANDO_APROVACAO, EstadoNota.RASCUNHO)


def nota_em_revisao(db: Session, nota_id: int) -> Nota:
    nota = carregar_nota(db, nota_id)
    if nota is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nota não encontrada")
    if nota.estado not in EM_REVISAO:
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta nota não está aguardando aprovação")
    return nota


def item_saida(i: ItemAnalisado) -> ItemAnaliseSaida:
    p, s, it = i.produto, i.sugestao, i.item
    return ItemAnaliseSaida(
        item_id=it.id, n_item=it.n_item, x_prod=it.x_prod, c_prod=it.c_prod, c_ean=it.c_ean,
        ncm=it.ncm, u_com=it.u_com, q_com=it.q_com, v_un_com=it.v_un_com,
        produto=ProdutoCasado(
            id=p.id, nome=p.nome, categoria_id=p.categoria_id, categoria_nome=p.categoria.nome,
            unidade_venda=p.unidade_venda, preco_atual=p.preco_venda, estoque_atual=p.estoque_atual,
            preco_travado=p.preco_travado is not None,
            margem_individual=p.margem_individual.percentual if p.margem_individual else None,
        ) if p else None,
        casado_por=i.casado_por, fator=i.fator, custo_unitario=i.custo,
        quantidade_estoque=i.quantidade_estoque, estado=s.estado,
        margem_usada=s.margem_usada, margem_percentual=s.margem_percentual,
        preco_calculado=s.preco_calculado, preco_sugerido=s.preco_sugerido, preco_proposto=s.preco_proposto,
        preco_manual=i.escolha.get("preco_manual"), final=i.escolha.get("final"),
        restrita=i.restrita, restrita_motivo=i.restrita_motivo, decisao=i.decisao,
        reducao_confirmada=bool(i.escolha.get("reducao_confirmada")),
    )


def analise_saida(a: Analise) -> AnaliseSaida:
    mostrar = a.config.mostrar_restritos
    todos = a.itens  # restritos são processados como os outros (D14)
    estados = [i.sugestao.estado for i in todos]
    novos = estados.count(EstadoItem.NOVO)
    aumentos = estados.count(EstadoItem.AUMENTO)
    reducoes = estados.count(EstadoItem.REDUCAO)
    return AnaliseSaida(
        nota_id=a.nota.id, estado_nota=a.nota.estado,
        margem_global=a.config.margem_global, margem_nota=a.nota.margem_nota,
        arredondar_precos=a.config.arredondar_precos, mostrar_restritos=mostrar,
        itens=[item_saida(i) for i in a.visiveis],
        ocultos=[item_saida(i) for i in a.ocultos] if mostrar else [],
        contadores=Contadores(
            exibidos=len(a.visiveis), ocultos=len(a.ocultos) if mostrar else 0,
            novos=novos, aumentos=aumentos, reducoes=reducoes,
            sem_mudanca=estados.count(EstadoItem.SEM_MUDANCA),
            travados=estados.count(EstadoItem.TRAVADO),
            propostas=novos + aumentos + reducoes,
        ),
    )


@router.get("/{nota_id}/analise")
def analise(nota_id: int, db: DbSession) -> AnaliseSaida:
    """Etapa 2. A primeira abertura marca a nota como aberta (tira o destaque verde)."""
    nota = nota_em_revisao(db, nota_id)
    if nota.aberta_em is None:
        nota.aberta_em = datetime.now()
        db.commit()
    return analise_saida(analisar(db, nota))


# --- Rascunho ---


def rascunho(db: Session, nota_id: int) -> RascunhoNota:
    r = db.get(RascunhoNota, nota_id)
    if r is None:
        r = RascunhoNota(nota_id=nota_id, escolhas={"itens": {}})
        db.add(r)
    r.escolhas.setdefault("itens", {})
    return r


def escolha_do_item(r: RascunhoNota, item_id: int) -> dict[str, Any]:
    return r.escolhas["itens"].setdefault(str(item_id), {})


def salvar(r: RascunhoNota) -> None:
    flag_modified(r, "escolhas")  # JSON mutado no lugar
    r.salvo_em = datetime.now()


def _achar(a: Analise, item_id: int) -> ItemAnalisado:
    for i in a.itens:
        if i.item.id == item_id:
            return i
    raise HTTPException(status.HTTP_404_NOT_FOUND, "Item não encontrado nesta nota")


@router.patch("/{nota_id}/itens/{item_id}/preco")
def acao_preco(nota_id: int, item_id: int, dados: AcaoPreco, db: DbSession) -> ItemAnaliseSaida:
    """N8. O preço manual e o "terminar em" valem só para este item nesta revisão."""
    nota = nota_em_revisao(db, nota_id)
    antes = _achar(analisar(db, nota), item_id)
    r = rascunho(db, nota_id)
    e = escolha_do_item(r, item_id)

    if dados.acao == "MANUAL":
        if dados.preco is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Informe o preço")
        e["preco_manual"], e["final"] = dados.preco, None
    elif dados.acao == "TERMINAR_EM":
        if antes.sugestao.estado is EstadoItem.TRAVADO and e.get("preco_manual") is None:
            raise HTTPException(status.HTTP_409_CONFLICT, "Item com preço travado não tem preço sugerido")
        if dados.final is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Escolha o final")
        e["final"], e["preco_manual"] = dados.final, None
    else:
        e.pop("preco_manual", None)
        e.pop("final", None)
    e.pop("reducao_confirmada", None)  # mudou o preço: a redução precisa ser confirmada de novo
    salvar(r)
    db.commit()
    return item_saida(_achar(analisar(db, nota), item_id))


@router.put("/{nota_id}/margem")
def margem_da_nota(nota_id: int, dados: MargemNota, db: DbSession, usuario: UsuarioAtual) -> AnaliseSaida:
    """Dec-6: margem só desta nota; "Salvar como padrão" também troca a global."""
    nota = nota_em_revisao(db, nota_id)
    nota.margem_nota = dados.percentual
    if dados.salvar_como_padrao and dados.percentual is not None:
        config = db.get(Configuracao, 1)
        assert config is not None
        antes = config.margem_global
        config.margem_global = dados.percentual
        historico.registrar(
            db, TipoHistorico.CONFIGURACAO, f"Margem global alterada para {dados.percentual}% (pela nota)",
            usuario, entidade="configuracao", entidade_id=1,
            antes={"margem_global": antes}, depois={"margem_global": dados.percentual},
        )
    db.commit()
    return analise_saida(analisar(db, nota))


@router.post("/{nota_id}/itens/{item_id}/nao-restrito")
def nao_restrito(nota_id: int, item_id: int, db: DbSession, usuario: UsuarioAtual) -> ItemAnaliseSaida:
    """N11, "Não é restrito": marca manual que vence as regras. Produto já
    cadastrado é marcado na hora; item novo leva a marca no rascunho."""
    nota = nota_em_revisao(db, nota_id)
    i = _achar(analisar(db, nota), item_id)
    if i.produto is not None:
        restrita.aplicar_marca(db, i.produto, restrita.MarcaRestrita.NAO_RESTRITO)
        historico.registrar(
            db, TipoHistorico.ALTERACAO_PRODUTO, f"{i.produto.nome} marcado como não restrito", usuario,
            entidade="produto", entidade_id=i.produto.id, depois={"restrita": "NAO_RESTRITO"},
        )
    else:
        r = rascunho(db, nota_id)
        escolha_do_item(r, item_id)["restrita_marca"] = "NAO_RESTRITO"
        salvar(r)
    db.commit()
    return item_saida(_achar(analisar(db, nota), item_id))
