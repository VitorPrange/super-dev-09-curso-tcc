"""Revisão da nota: etapa 2 (análise e menu ⋯ do item, N8) e, no encontro 6,
etapa 3 (decisões, rascunho, aplicar, rejeitar)."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.database import DbSession
from app.models import Categoria, Configuracao, Nota, Parcela, Produto, RascunhoNota
from app.models.enums import EstadoNota, SituacaoParcela, TipoHistorico
from app.schemas.nota import ParcelaSaida
from app.schemas.revisao import (
    AcaoPreco,
    Aplicado,
    AnaliseSaida,
    Confirmacao,
    Contadores,
    DecisaoSaida,
    EscolhaItem,
    ItemAnaliseSaida,
    ItemDecisaoSaida,
    MargemNota,
    NovaParcela,
    ProdutoCasado,
    ProdutoParecido,
    Selecao,
)
from app.seguranca import UsuarioAtual, usuario_atual
from app.servicos import aplicar as aplicar_svc
from app.servicos import gtin, historico, restrita
from app.servicos.analise import Analise, CasadoPor, Decisao, ItemAnalisado, analisar, carregar_nota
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
        codigo_unidade=gtin.codigo_da_unidade(it), fator_nota=gtin.fator_da_nota(it),
        ncm=it.ncm, u_com=it.u_com, q_com=it.q_com, v_un_com=it.v_un_com,
        produto=ProdutoCasado(
            id=p.id, nome=p.nome, categoria_id=p.categoria_id, categoria_nome=p.categoria.nome,
            unidade_venda=p.unidade_venda, preco_atual=p.preco_venda, estoque_atual=p.estoque_atual,
            preco_travado=p.preco_travado is not None,
            margem_individual=p.margem_individual.percentual if p.margem_individual else None,
        ) if p else None,
        casado_por=i.casado_por, fator=i.fator, custo_unitario=i.custo,
        custo_manual=i.escolha.get("custo_manual") is not None,
        quantidade_estoque=i.quantidade_estoque, estado=s.estado,
        margem_usada=s.margem_usada, margem_percentual=s.margem_percentual,
        preco_calculado=s.preco_calculado, preco_sugerido=s.preco_sugerido, preco_proposto=s.preco_proposto,
        preco_manual=i.escolha.get("preco_manual"), final=i.escolha.get("final"),
        restrita=i.restrita, restrita_motivo=i.restrita_motivo, decisao=i.decisao,
        reducao_confirmada=bool(i.escolha.get("reducao_confirmada")),
        parecidos=[ProdutoParecido(id=pid, nome=nome) for pid, nome in i.parecidos],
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


# --- Etapa 3: Você decide (encontro 6) ---


def decisao_saida(db: Session, a: Analise) -> DecisaoSaida:
    plano = aplicar_svc.montar_plano(a)
    itens = []
    for p in plano.itens:
        i = p.analisado
        e = i.escolha
        itens.append(
            ItemDecisaoSaida(
                **item_saida(i).model_dump(),
                cadastro=e.get("cadastro"),
                vincular_produto_id=i.produto.id if i.casado_por is CasadoPor.ESCOLHA and i.produto else None,
                atualizar_preco=bool(e.get("atualizar_preco")),
                entrada=p.entrada,
                estoque_entrar=(e.get("estoque") or {}).get("entrar", True),
                pendencia=p.pendencia,
            )
        )
    r = db.get(RascunhoNota, a.nota.id)
    return DecisaoSaida(
        nota_id=a.nota.id, estado_nota=a.nota.estado,
        margem_global=a.config.margem_global, margem_nota=a.nota.margem_nota,
        arredondar_precos=a.config.arredondar_precos,
        modo_entrada_estoque=a.config.modo_entrada_estoque,
        estoque_minimo_padrao=a.config.estoque_minimo_padrao,
        itens=itens,
        parcelas=[ParcelaSaida.model_validate(pa) for pa in a.nota.parcelas],
        selecao=Selecao(
            cadastros=plano.cadastros, vinculos=plano.vinculos, precos=plano.precos,
            reducoes=plano.reducoes, entradas=plano.entradas, alteracoes=plano.alteracoes,
            pendencias=plano.pendencias, pode_aplicar=plano.pode_aplicar,
        ),
        rascunho_salvo_em=r.salvo_em if r else None,
    )


@router.get("/{nota_id}/decisao")
def decisao(nota_id: int, db: DbSession) -> DecisaoSaida:
    """Etapa 3: itens com a decisão atual, entrada de estoque, parcelas e "Sua seleção"."""
    return decisao_saida(db, analisar(db, nota_em_revisao(db, nota_id)))


@router.put("/{nota_id}/itens/{item_id}/escolha")
def escolher(nota_id: int, item_id: int, dados: EscolhaItem, db: DbSession) -> DecisaoSaida:
    """Dec-1, Dec-2, Dec-3, Dec-11 e N2. Grava só no rascunho; nada muda no catálogo."""
    nota = nota_em_revisao(db, nota_id)
    atual = _achar(analisar(db, nota), item_id)
    enviados = dados.model_fields_set
    novo = aplicar_svc.eh_novo(atual)

    if "decisao" in enviados and dados.decisao is not None:
        if novo and dados.decisao not in aplicar_svc.ITENS_NOVOS:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Item novo: escolha cadastrar, vincular ou não cadastrar")
        if not novo and dados.decisao not in (Decisao.ATUALIZAR, Decisao.MANTER):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Item já cadastrado: escolha atualizar ou manter o preço")
    if dados.vincular_produto_id is not None:
        p = db.get(Produto, dados.vincular_produto_id)
        if p is None or not p.ativo or not restrita.pode_ver(db, p):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Produto para vincular não encontrado")
    if dados.cadastro is not None:
        c = dados.cadastro
        if c.categoria_id is not None and db.get(Categoria, c.categoria_id) is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Categoria não encontrada")
        if c.codigo_barras:
            outro = db.scalar(select(Produto).where(Produto.codigo_barras == c.codigo_barras))
            if outro is not None:
                raise HTTPException(
                    status.HTTP_409_CONFLICT,
                    {"mensagem": f"Código de barras já usado por {outro.nome}", "produto_id": outro.id},
                )

    r = rascunho(db, nota_id)
    e = escolha_do_item(r, item_id)
    for campo in enviados:
        valor = getattr(dados, campo)
        if valor is None:
            e.pop(campo, None)
        elif campo in ("cadastro", "estoque"):
            e[campo] = (e.get(campo) or {}) | valor.model_dump(mode="json", exclude_unset=True)
        elif campo in ("fator", "custo_manual"):
            e[campo] = str(valor)
        else:
            e[campo] = valor.value if hasattr(valor, "value") else valor
    if e.get("decisao") != Decisao.VINCULAR:
        e.pop("vincular_produto_id", None)
    if e.get("restrita_marca") == "AUTO":
        e.pop("restrita_marca")
    # Dec-11: o que muda o preço proposto pede nova confirmação de redução.
    if enviados & {"decisao", "vincular_produto_id", "fator", "custo_manual", "atualizar_preco"} and "reducao_confirmada" not in enviados:
        e.pop("reducao_confirmada", None)
    salvar(r)
    db.commit()
    return decisao_saida(db, analisar(db, nota))


@router.post("/{nota_id}/rascunho")
def salvar_rascunho(nota_id: int, db: DbSession) -> DecisaoSaida:
    """N7 "Revisar depois": a nota fica como rascunho, com as escolhas guardadas."""
    nota = nota_em_revisao(db, nota_id)
    salvar(rascunho(db, nota_id))
    nota.estado = EstadoNota.RASCUNHO
    db.commit()
    return decisao_saida(db, analisar(db, nota))


@router.post("/{nota_id}/parcelas", status_code=status.HTTP_201_CREATED)
def adicionar_parcela(nota_id: int, dados: NovaParcela, db: DbSession) -> DecisaoSaida:
    """Dec-4: parcela lançada à mão; vira conta a pagar só quando a nota for aplicada."""
    nota = nota_em_revisao(db, nota_id)
    nota.parcelas.append(
        Parcela(
            numero=dados.numero, vencimento=dados.vencimento, valor=dados.valor,
            situacao=SituacaoParcela.PREVISTA, fornecedor_id=nota.fornecedor_id, do_xml=False,
        )
    )
    db.commit()
    return decisao_saida(db, analisar(db, nota))


@router.delete("/{nota_id}/parcelas/{parcela_id}")
def remover_parcela(nota_id: int, parcela_id: int, db: DbSession) -> DecisaoSaida:
    nota = nota_em_revisao(db, nota_id)
    pa = next((p for p in nota.parcelas if p.id == parcela_id), None)
    if pa is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Parcela não encontrada nesta nota")
    if pa.do_xml:
        raise HTTPException(status.HTTP_409_CONFLICT, "Parcela que veio no XML não pode ser removida")
    nota.parcelas.remove(pa)
    db.delete(pa)
    db.commit()
    return decisao_saida(db, analisar(db, nota))


@router.post("/{nota_id}/aplicar")
def aplicar(nota_id: int, dados: Confirmacao, db: DbSession, usuario: UsuarioAtual) -> Aplicado:
    """3.10: tudo ou nada. Qualquer erro desfaz a transação ("Nada foi aplicado", Dec-10)."""
    if not dados.autorizado:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Marque a autorização para aplicar")
    nota = nota_em_revisao(db, nota_id)
    plano = aplicar_svc.montar_plano(analisar(db, nota))
    try:
        aplicar_svc.aplicar(db, plano, usuario)
        db.commit()
    except aplicar_svc.NaoPodeAplicar as erro:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {"mensagem": f"Nada foi aplicado. {erro.mensagem}.", "pendencias": erro.pendencias},
        ) from erro
    except Exception:
        db.rollback()
        raise
    return Aplicado(
        nota_id=nota.id, estado=nota.estado, cadastros=plano.cadastros, vinculos=plano.vinculos,
        precos=plano.precos, reducoes=plano.reducoes, entradas=plano.entradas,
    )


@router.post("/{nota_id}/rejeitar")
def rejeitar(nota_id: int, db: DbSession, usuario: UsuarioAtual) -> dict[str, Any]:
    """N7 "Rejeitar todas as propostas"."""
    nota = nota_em_revisao(db, nota_id)
    aplicar_svc.rejeitar(db, nota, usuario)
    db.commit()
    return {"nota_id": nota.id, "estado": nota.estado}
