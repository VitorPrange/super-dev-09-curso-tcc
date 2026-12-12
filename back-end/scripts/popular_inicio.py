"""Acrescenta dados fictícios ao banco do .env para ver o Início com tudo preenchido.

Não apaga nem altera o que já existe (configuração, produtos, notas e vendas continuam como estão).
Usa as rotas da própria API, então preço, estoque, financeiro e histórico ficam coerentes; só as datas
são empurradas para trás depois, porque o sistema sempre grava "agora". É uma transação só: ou entra tudo, ou nada.

Uso (na pasta back-end, com o .venv ativo):
    python -m scripts.popular_inicio            # grava
    python -m scripts.popular_inicio --ensaio   # faz tudo e desfaz no fim, só para conferir

O que entra: produtos com estoque baixo, contas atrasadas e a vencer em 7 dias, notas para analisar (uma em
rascunho e uma aguardando ciência), notas com etiquetas para trocar, manifestações finais pendentes e vendas
das últimas duas semanas. As datas contam a partir de hoje.

As manifestações e a nota "da SEFAZ" são simuladas: as chaves são inventadas e não existem no site do governo.
"""

import os
import sys
from collections.abc import Callable
from datetime import date, datetime, time, timedelta
from decimal import Decimal

os.environ["SEFAZ_AGENDADOR"] = "0"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import func, select, update  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.database import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Lancamento, MovimentoEstoque, Nota, Produto, RegistroHistorico, Usuario, Venda  # noqa: E402
from app.models.enums import EstadoNota, Manifestacao, OrigemNota  # noqa: E402
from app.seguranca import usuario_atual  # noqa: E402
from scripts.seed_demo import CATALOGO, CATEGORIAS, nome_bonito, ok  # noqa: E402
from scripts.xml_exemplo import (  # noqa: E402
    EXEMPLOS, FARELO, FORNECEDOR_A, FORNECEDOR_C, MILHO, RACAO, Exemplo, Item, _parcelas, chave, lote, montar,
)

# nome, código de barras, preço (centavos), categoria, saldo final, mínimo, vendidos nas últimas semanas
PRODUTOS = [
    ("Vermífugo cães até 10 kg", "7891000200018", 3890, "PET", 0, 5, 4),
    ("Areia sanitária 4 kg", "7891000200025", 1890, "PET", 2, 10, 9),
    ("Ração cães adultos carne 15 kg", "7891000200032", 13990, "PET", 3, 8, 5),
    ("Coleira antipulgas M", "7891000200049", 6490, "PET", 1, 6, 3),
    ("Mistura para pássaros 500 g", "7891000200056", 990, "PET", 4, 12, 8),
    ("Adubo NPK 10-10-10 1 kg", "7891000200063", 1650, "SEMENTES", 0, 6, 6),
    ("Shampoo neutro pet 500 ml", "7891000200070", 2290, "PET", 18, 5, 2),
    ("Semente de alface crespa", "7891000200087", 350, "SEMENTES", 60, 10, 12),
    ("Semente de tomate cereja", "7891000200094", 490, "SEMENTES", 45, 10, 7),
    ("Suplemento vitamínico aves 1 kg", "7891000200100", 4590, "SUPLEMENTOS", 14, 4, 2),
]
FORMAS = ["PIX", "DINHEIRO", "DEBITO", "PIX", "CREDITO"]
CLIENTES = [None, "seu Luiz", None, "dona Marta", None, None, "sítio do Beto"]


def gravar_no_passado(db: Session, dias: int, hora: int, fazer: Callable[[], object], minuto: int = 0) -> object:
    """Roda e empurra para trás o que acabou de ser gravado (vendas, estoque, financeiro e histórico)."""
    modelos = (Venda, MovimentoEstoque, RegistroHistorico, Lancamento)
    antes = {m: db.scalar(select(func.max(m.id))) or 0 for m in modelos}
    r = fazer()
    em = min(datetime.combine(date.today() - timedelta(days=dias), time(hora, minuto)), datetime.now())
    for m in (Venda, MovimentoEstoque, RegistroHistorico):
        db.execute(update(m).where(m.id > antes[m]).values(em=em))
    db.execute(update(Lancamento).where(Lancamento.id > antes[Lancamento]).values(data=em.date(), criado_em=em))
    db.commit()
    return r


def popular(db: Session, usuario: Usuario) -> None:
    api = TestClient(app)
    hoje = date.today()

    def no_passado(dias: int, hora: int, fazer: Callable[[], object], minuto: int = 0) -> object:
        return gravar_no_passado(db, dias, hora, fazer, minuto)

    existentes = {c["nome"]: c["id"] for c in ok(api.get("/api/categorias"))}
    cats = {n: existentes.get(n) or ok(api.post("/api/categorias", json={"nome": n}), 201)["id"] for n in CATEGORIAS}

    def produto(nome: str, ean: str, preco: int, cat: str, saldo: int, minimo: int = 0) -> int:
        r = api.get(f"/api/produtos/codigo/{ean}")
        if r.status_code == 200:
            return r.json()["id"]
        return no_passado(30, 9, lambda: ok(api.post("/api/produtos", json={
            "nome": nome, "codigo_barras": ean, "preco_venda": preco, "categoria_id": cats[cat],
            "estoque_inicial": saldo, "estoque_minimo": minimo}), 201))["id"]

    for nome, ean, preco, cat, saldo in CATALOGO:
        produto(nome, ean, preco, cat, saldo)
    ja_havia = set(db.scalars(select(Produto.id)))
    ids = {nome: produto(nome, ean, preco, cat, saldo + vendidos, minimo)
           for nome, ean, preco, cat, saldo, minimo, vendidos in PRODUTOS}
    print(f"Produtos: {len(ids) + len(CATALOGO)}")

    def vender(itens: dict[int, int], forma: str, cliente: str | None = None) -> dict:
        return ok(api.post("/api/vendas", json={
            "itens": [{"produto_id": p, "quantidade": q} for p, q in itens.items()], "forma_pagamento": forma,
            "parcelas": 3 if forma == "CREDITO" else None, "observacao": cliente}), 201)

    # Espalha os vendidos de cada produto do dia -14 até hoje, em vendas de um ou dois itens.
    # Quem já existia fica de fora: o saldo dele não foi preparado para estas vendas.
    dias: dict[int, dict[int, int]] = {}
    for i, (nome, *_, vendidos) in enumerate(PRODUTOS):
        if ids[nome] in ja_havia:
            continue
        partes = [vendidos - vendidos // 2 - vendidos // 4, vendidos // 2, vendidos // 4]
        for parte, dia in zip(partes, (13 - i % 5, 7 - i % 4, 2 - i % 3), strict=True):
            if parte:
                dias.setdefault(dia, {})[ids[nome]] = parte
    n = 0
    for dia in sorted(dias, reverse=True):
        itens = list(dias[dia].items())
        for j in range(0, len(itens), 2):
            forma, cliente = FORMAS[n % len(FORMAS)], CLIENTES[n % len(CLIENTES)]
            hora = 9 + j if dia else 8
            no_passado(dia, hora, lambda i=itens[j:j + 2], f=forma, c=cliente: vender(dict(i), f, c), 10 + 7 * n % 45)
            n += 1
    ok(api.post("/api/vendas/so-valor", json={"valor": 12000, "forma_pagamento": "DINHEIRO", "observacao": "dona Marta, fiado do mês"}), 201)
    errada = vender({ids["Semente de alface crespa"]: 10}, "DEBITO")
    ok(api.post(f"/api/vendas/{errada['id']}/estornar", json={"motivo": "Quantidade digitada errada"}))
    print(f"Vendas: {n + 2} (uma estornada)")

    # Um lote de números ainda não usados (1 a 4 ficam livres para `xml_exemplo --lote`).
    def ja_tem(ex: Exemplo) -> bool:
        return db.scalar(select(Nota.id).where(Nota.chave == ex.chave)) is not None
    num = next(k for k in range(5, 900) if not any(ja_tem(e) for e in lote(k)))
    unica, hoje_vence, atrasada, tres_dias, tres_parcelas, meio_atrasada, seis, _, rejeitar = lote(num)
    por_nome = {e.arquivo[:2]: e for e in EXEMPLOS}
    destaque = Exemplo("destaque.xml", num * 1000 + 50, FORNECEDOR_A, [
        Item(RACAO.c_prod, RACAO.x_prod, "20", "86.00", RACAO.c_ean),
        Item(MILHO.c_prod, MILHO.x_prod, "15", "55.00", MILHO.c_ean),
        Item(FARELO.c_prod, FARELO.x_prod, "12", "44.10", FARELO.c_ean),
        Item("CG-12", "COMEDOURO GALVANIZADO 12KG", "6", "48.90", c_ean="7891000200117", ncm="73269090"),
        Item("SM-05", "SEMENTE MILHO HIBRIDO 5KG", "10", "62.00", c_ean="7891000200124", ncm="10051000"),
    ], emissao=(hoje - timedelta(days=1)).isoformat())
    total = sum(Decimal(i.q_com) * Decimal(i.v_un_com) for i in destaque.itens)
    destaque.duplicatas = _parcelas(f"{total:.2f}", [28, 56], hoje)

    def importar(ex: Exemplo, dias: int, hora: int) -> int | None:
        """None se a nota já estava no banco (aí ela fica como está)."""
        if ja_tem(ex):
            return None
        r = no_passado(dias, hora, lambda: ok(api.post("/api/notas/importar", files=[("arquivos", (ex.arquivo, montar(ex).encode(), "text/xml"))])))
        assert r[0]["status"] == "PRONTA", r
        nid = r[0]["nota_id"]
        em = min(datetime.combine(hoje - timedelta(days=dias), datetime.min.time()).replace(hour=hora), datetime.now())
        db.execute(update(Nota).where(Nota.id == nid).values(recebida_em=em))
        db.commit()
        return nid

    def aplicar(ex: Exemplo, categoria: str, dias: int, concluir: bool) -> int | None:
        nid = importar(ex, dias, 8)
        if nid is None:
            return None
        ok(api.get(f"/api/notas/{nid}/analise"))
        for item in ok(api.get(f"/api/notas/{nid}/decisao"))["itens"]:
            if item.get("pendencia"):
                ok(api.put(f"/api/notas/{nid}/itens/{item['item_id']}/escolha", json={
                    "cadastro": {"categoria_id": cats[categoria], "nome": nome_bonito(item["x_prod"])}}))
        no_passado(dias, 10, lambda: ok(api.post(f"/api/notas/{nid}/aplicar", json={"autorizado": True})))
        if concluir:
            ok(api.post(f"/api/notas/{nid}/etiquetas/todas"))
            no_passado(dias, 11, lambda: ok(api.post(f"/api/notas/{nid}/concluir")))
        return nid

    # Aplicadas: viram contas a pagar; as não concluídas ficam com etiquetas para trocar.
    confirmar = [aplicar(tres_parcelas, "SUPLEMENTOS", 12, True), aplicar(atrasada, "RAÇÕES", 11, True),
                 aplicar(tres_dias, "SUPLEMENTOS", 9, True)]
    aplicar(seis, "SUPLEMENTOS", 8, True)
    aplicar(meio_atrasada, "SUPLEMENTOS", 5, False)
    aplicar(hoje_vence, "SUPLEMENTOS", 3, False)
    aplicar(por_nome["02"], "RAÇÕES", 1, False)

    # Esperando análise.
    for i, ex in enumerate((por_nome["05"], por_nome["07"], por_nome["08"], por_nome["11"], rejeitar)):
        importar(ex, 4 - i, 14)
    rascunho = importar(unica, 1, 16)
    ok(api.get(f"/api/notas/{rascunho}/analise"))
    ok(api.post(f"/api/notas/{rascunho}/rascunho"))

    # Manifestações finais pendentes: como se tivessem vindo da SEFAZ com a ciência já dada.
    for nid, autorizada in zip(confirmar, (40, 60, 82), strict=True):
        em = datetime.now().replace(microsecond=0) - timedelta(days=autorizada)
        db.execute(update(Nota).where(Nota.id == nid).values(
            origem=OrigemNota.SEFAZ, manifestacao=Manifestacao.CIENCIA, autorizada_em=em, ciencia_em=em))
    # Só o resumo, à espera da ciência.
    numero = num * 1000 + 60
    db.add(Nota(
        chave=chave(FORNECEDOR_C[0], numero), numero=str(numero), serie="1", emitente_documento=FORNECEDOR_C[0],
        emitente_nome=FORNECEDOR_C[1], fornecedor_id=db.scalar(select(Nota.fornecedor_id).where(Nota.id == confirmar[0])),
        emitida_em=datetime.now() - timedelta(days=1), autorizada_em=datetime.now() - timedelta(days=1),
        recebida_em=datetime.now() - timedelta(hours=5), origem=OrigemNota.SEFAZ,
        estado=EstadoNota.AGUARDANDO_CIENCIA, valor_total=187450,
    ))
    db.commit()

    for descricao, valor, dias_ate in (("Aluguel da loja", 180000, -4), ("Conta de água", 9740, 2), ("Conta de luz", 31280, 5), ("Internet e telefone", 12990, 6)):
        ok(api.post("/api/financeiro/contas", json={"descricao": descricao, "valor": valor,
                                                    "vencimento": (hoje + timedelta(days=dias_ate)).isoformat()}), 201)
    paga = ok(api.post("/api/financeiro/contas", json={"descricao": "Contador", "valor": 45000,
                                                       "vencimento": (hoje - timedelta(days=6)).isoformat()}), 201)
    ok(api.post(f"/api/financeiro/contas/{paga['id']}/pagar", json={"forma_pagamento": "PIX", "data": (hoje - timedelta(days=6)).isoformat()}))

    importar(destaque, 0, 23)  # a mais recente: é a que o Início destaca
    c = ok(api.get("/api/inicio"))["cartoes"]
    print("Início:", ", ".join(f"{k}={v}" for k, v in c.items()))


def main(ensaio: bool, popular: Callable[[Session, Usuario], None] = popular) -> int:
    """Transação única: ou entra tudo, ou nada (o ensaio desfaz no fim)."""
    with engine.connect() as con, con.begin() as tx:
        with Session(bind=con, join_transaction_mode="create_savepoint", expire_on_commit=False) as db:
            usuario = db.scalar(select(Usuario))
            if usuario is None:
                print("Nenhuma conta. Crie uma na tela (Criar conta) antes.")
                return 1

            def a_mesma():
                db.expire_all()
                yield db
            app.dependency_overrides |= {get_db: a_mesma, usuario_atual: lambda: usuario}
            try:
                popular(db, usuario)
            finally:
                app.dependency_overrides.clear()
        if ensaio:
            tx.rollback()
            print("Ensaio: nada foi gravado.")
    return 0


if __name__ == "__main__":
    sys.exit(main("--ensaio" in sys.argv[1:]))
