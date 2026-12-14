"""Enche o banco do .env com cerca de 1.000 registros fictícios, para testar as telas no limite.

250 produtos, 150 notas, 400 vendas, 150 contas a pagar e 50 lançamentos, espalhados por cinco meses. Inclui casos
extremos: nomes no tamanho máximo, valores altos, uma nota com 60 itens, notas rejeitadas e com erro.
Como o popular_inicio, só acrescenta (não altera o que existe) e grava tudo ou nada.

Uso (na pasta back-end, com o .venv ativo):
    python -m scripts.popular_volume            # grava; rodar de novo acrescenta outro tanto
    python -m scripts.popular_volume --ensaio   # faz tudo e desfaz no fim
"""

import random
import sys
from datetime import date, datetime, time, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.main import app
from app.models import MovimentoEstoque, Nota, Produto, Usuario
from app.models.enums import EstadoNota, Manifestacao, OrigemNota
from scripts.popular_inicio import gravar_no_passado, main
from scripts.seed_demo import nome_bonito, ok
from scripts.xml_exemplo import Exemplo, Item, _parcelas, chave, cnpj, montar

DIAS = 150
N_PRODUTOS, N_NOTAS, N_VENDAS, N_CONTAS, N_LANCAMENTOS = 250, 150, 400, 150, 50
CATEGORIAS = ["RAÇÕES", "SEMENTES", "SUPLEMENTOS", "PET", "GRANEL", "FERRAMENTAS", "JARDINAGEM", "VETERINÁRIA", "AQUARISMO",
              "EQUIPAMENTOS PARA ORDENHA E MANEJO DE GADO LEITEIRO"]
# base, categoria, unidade, preço mínimo e máximo (centavos)
TIPOS = [
    ("Ração cães adultos", "PET", "UN", 8900, 28900), ("Ração gatos castrados", "PET", "UN", 5900, 31900),
    ("Ração bovina", "RAÇÕES", "UN", 8900, 15900), ("Ração aves postura", "RAÇÕES", "UN", 6900, 12900),
    ("Semente de", "SEMENTES", "UN", 290, 1290), ("Sal mineral", "SUPLEMENTOS", "UN", 7900, 18900),
    ("Milho quebrado", "GRANEL", "KG", 280, 590), ("Enxada", "FERRAMENTAS", "UN", 3900, 11900),
    ("Adubo orgânico", "JARDINAGEM", "UN", 1290, 6900), ("Vermífugo", "VETERINÁRIA", "UN", 1590, 9900),
    ("Ração peixes", "AQUARISMO", "UN", 990, 5900), ("Balde graduado", "EQUIPAMENTOS PARA ORDENHA E MANEJO DE GADO LEITEIRO", "UN", 2900, 48900),
]
VARIACOES = ["premium", "tradicional", "extra", "filhote", "frango e arroz", "carne", "salmão", "alface", "tomate", "cenoura", "reforçada", "especial", "natural"]
TAMANHOS = ["500 g", "1 kg", "3 kg", "5 kg", "10 kg", "15 kg", "25 kg", "40 kg"]
FORNECEDORES = [(cnpj(f"{60 + i:02d}1234560001"), nome) for i, nome in enumerate([
    "AGROPECUARIA VALE FICTICIO LTDA", "SEMENTES MODELO DO SUL S.A.", "PET ATACADO EXEMPLO", "NUTRIMAIS FICTICIA LTDA",
    "FERRAGENS EXEMPLO ME", "DISTRIBUIDORA DE PRODUTOS AGROPECUARIOS E VETERINARIOS COM NOME PROPOSITALMENTE COMPRIDO",
    "COOPERATIVA MISTA FICTICIA", "LABORATORIO VET MODELO", "CASA DO AQUARIO EXEMPLO", "TRANSPORTES E RACOES MODELO EIRELI",
])]
CLIENTES = ["seu Luiz", "dona Marta", "sítio do Beto", "Ana Paula", "Cooperativa do bairro", "fazenda Boa Vista", "João da esquina"]
CONTAS = ["Conta de luz", "Conta de água", "Aluguel da loja", "Internet e telefone", "Contador", "Seguro da loja", "Manutenção da balança", "Frete"]


def acertar_saldos(db: Session, depois_do_produto: int) -> int:
    """Os horários são sorteados dentro do dia: refaz o "saldo após" na ordem em que as movimentações aparecem."""
    saldo, mudou = {}, 0
    for m in db.scalars(select(MovimentoEstoque).where(MovimentoEstoque.produto_id > depois_do_produto)
                        .order_by(MovimentoEstoque.em, MovimentoEstoque.id)):
        saldo[m.produto_id] = saldo.get(m.produto_id, 0) + m.quantidade
        if m.saldo_apos != saldo[m.produto_id]:
            m.saldo_apos = saldo[m.produto_id]
            mudou += 1
    db.commit()
    return mudou


def popular(db: Session, usuario: Usuario) -> None:
    api, sorte, hoje = TestClient(app), random.Random(), date.today()

    def passado(dias: int, fazer, hora: int | None = None):
        return gravar_no_passado(db, dias, hora if hora is not None else sorte.randint(8, 17), fazer, sorte.randint(0, 59))

    ultimo_produto = db.scalar(select(func.max(Produto.id))) or 0
    existentes = {c["nome"]: c["id"] for c in ok(api.get("/api/categorias"))}
    cats = {n: existentes.get(n) or ok(api.post("/api/categorias", json={"nome": n}), 201)["id"] for n in CATEGORIAS}

    # ---- 1. planeja as vendas, para o saldo inicial de cada produto cobrir o que sai
    baixos = set(range(45))  # terminam no mínimo ou abaixo
    parados = {*range(45, 70), 71}  # nunca vendidos (o 71 é o de preço absurdo)
    vendidos = [0] * N_PRODUTOS
    vendas = []
    for _ in range(N_VENDAS):
        itens = {}
        for i in sorte.sample([p for p in range(N_PRODUTOS) if p not in parados], sorte.choice([1, 1, 1, 2, 2, 3, 5, 12])):
            itens[i] = sorte.choice([1, 1, 1, 2, 3, 5])
            vendidos[i] += itens[i]
        vendas.append((int(sorte.triangular(0, DIAS - 5, 10)), itens))

    # ---- 2. produtos
    prefixo = next(k for k in range(100, 999) if not db.scalar(
        select(func.count(Produto.id)).where(Produto.codigo_barras.like(f"7892{k}%"))))
    ids, precos, eans, nomes = [], [], [], []
    for i in range(N_PRODUTOS):
        base, cat, un, menor, maior = TIPOS[i % len(TIPOS)]
        nome = f"{base} {sorte.choice(VARIACOES)} {sorte.choice(TAMANHOS)} ref. {prefixo}{i:03d}"
        preco, minimo = sorte.randint(menor, maior), sorte.choice([3, 5, 10, 20])
        final = sorte.choice([0, 0, 1, minimo // 2, minimo]) if i in baixos else minimo + sorte.randint(1, 80)
        if i == 70:
            nome = ("Kit completo de ordenha manual com balde inox graduado, coador, escova e suporte de parede ref. " + "X" * 120)[:120]
        if i == 71:
            preco, final = 99_999_999, 99_999
        eans.append(f"7892{prefixo}{i:06d}")
        ids.append(passado(DIAS, lambda: ok(api.post("/api/produtos", json={
            "nome": nome, "codigo_barras": eans[-1], "preco_venda": preco, "categoria_id": cats[cat], "unidade_venda": un,
            "estoque_inicial": final + vendidos[i], "estoque_minimo": minimo,
            "observacoes": "Produto fictício para teste de volume."}), 201), 8)["id"])
        precos.append(preco)
        nomes.append(nome)
    print(f"Produtos: {len(ids)}")

    # ---- 3. vendas, notas, contas e lançamentos, do mais antigo para o mais novo
    num = next(k for k in range(100, 900) if not db.scalar(select(func.count(Nota.id)).where(Nota.numero.like(f"{k}___"))))
    contagem = {"notas": 0, "vendas": 0, "contas": 0, "lançamentos": 0}

    def vender(itens: dict[int, int]) -> None:
        forma = sorte.choice(["PIX", "PIX", "DINHEIRO", "DEBITO", "CREDITO", "OUTRO"])
        v = ok(api.post("/api/vendas", json={
            "itens": [{"produto_id": ids[i], "quantidade": q} for i, q in itens.items()], "forma_pagamento": forma,
            "parcelas": sorte.randint(1, 12) if forma == "CREDITO" else None,
            "observacao": sorte.choice(CLIENTES) if sorte.random() < 0.3 else None}), 201)
        if sorte.random() < 0.04:
            ok(api.post(f"/api/vendas/{v['id']}/estornar", json={"motivo": "Cliente desistiu"}))
        contagem["vendas"] += 1

    def item_de_nota(n: int, j: int) -> Item:
        if sorte.random() < 0.2:
            return Item(f"NV{n}{j:02d}", f"PRODUTO NOVO {sorte.choice(VARIACOES).upper()} {num}{n:03d}{j:02d}", str(sorte.randint(2, 40)), f"{sorte.uniform(5, 180):.2f}")
        i = sorte.randrange(72, N_PRODUTOS)  # fora dos de estoque baixo e dos extremos
        custo = precos[i] / 100 / 1.7 * sorte.uniform(0.8, 1.25)
        nome = nomes[i].upper().encode("ascii", "ignore").decode()
        return Item(f"P{i:03d}", nome, str(sorte.randint(2, 40)), f"{max(custo, 0.5):.2f}", eans[i])

    def nota(n: int, dias: int, destino: str) -> None:
        emitente = FORNECEDORES[n % len(FORNECEDORES)]
        numero = num * 1000 + n
        quando = datetime.combine(hoje - timedelta(days=dias), time(sorte.randint(7, 18), sorte.randint(0, 59)))
        quando = min(quando, datetime.now())
        contagem["notas"] += 1
        if destino == "CIENCIA":
            fornecedor = db.scalar(select(Nota.fornecedor_id).where(Nota.emitente_documento == emitente[0]).limit(1))
            db.add(Nota(chave=chave(emitente[0], numero), numero=str(numero), serie="1", emitente_documento=emitente[0], emitente_nome=emitente[1],
                        fornecedor_id=fornecedor, emitida_em=quando, autorizada_em=quando, recebida_em=quando, origem=OrigemNota.SEFAZ,
                        estado=EstadoNota.AGUARDANDO_CIENCIA, valor_total=sorte.randint(20_000, 900_000)))
            db.commit()
            return
        ex = Exemplo(f"nota-{numero}.xml", numero, emitente, [item_de_nota(n, j) for j in range(60 if n == 0 else sorte.choice([1, 2, 3, 4, 8]))],
                     emissao=(quando - timedelta(days=1)).date().isoformat())
        total = sum(int(round(float(i.q_com) * float(i.v_un_com), 2) * 100) for i in ex.itens) / 100
        if sorte.random() < 0.6:
            ex.duplicatas = _parcelas(f"{total:.2f}", sorte.choice([[30], [30, 60], [30, 60, 90]]), quando.date())
        conteudo = b"Isto nao e um XML." if destino == "ERRO" else montar(ex).encode()
        r = passado(dias, lambda: ok(api.post("/api/notas/importar", files=[("arquivos", (ex.arquivo, conteudo, "text/xml"))])), 7)[0]
        nid = r["nota_id"]
        db.execute(update(Nota).where(Nota.id == nid).values(recebida_em=quando) if nid else update(Nota).where(
            Nota.arquivo_nome == ex.arquivo).values(recebida_em=quando))
        db.commit()
        if destino in ("ERRO", "PENDENTE"):
            return
        if destino == "REJEITADA":
            passado(dias, lambda: ok(api.post(f"/api/notas/{nid}/rejeitar")))
            return
        ok(api.get(f"/api/notas/{nid}/analise"))
        if destino == "RASCUNHO":
            ok(api.post(f"/api/notas/{nid}/rascunho"))
            return
        for item in ok(api.get(f"/api/notas/{nid}/decisao"))["itens"]:
            if item.get("pendencia"):
                ok(api.put(f"/api/notas/{nid}/itens/{item['item_id']}/escolha", json={
                    "cadastro": {"categoria_id": cats[sorte.choice(CATEGORIAS)], "nome": nome_bonito(item["x_prod"])}}))
        passado(dias, lambda: ok(api.post(f"/api/notas/{nid}/aplicar", json={"autorizado": True})))
        if destino != "APLICADA":
            ok(api.post(f"/api/notas/{nid}/etiquetas/todas"))
            passado(dias, lambda: ok(api.post(f"/api/notas/{nid}/concluir")), 18)
        if destino == "MANIFESTAR":  # simulada, como se a ciência já tivesse sido dada
            db.execute(update(Nota).where(Nota.id == nid).values(
                origem=OrigemNota.SEFAZ, manifestacao=Manifestacao.CIENCIA, autorizada_em=quando, ciencia_em=quando))
            db.commit()
        # A maior parte das parcelas já vencidas foi paga no vencimento.
        for p in ok(api.get(f"/api/notas/{nid}"))["parcelas"]:
            venceu = (hoje - date.fromisoformat(p["vencimento"])).days
            if venceu > 0 and sorte.random() < 0.85:
                pagar(p["id"], venceu)

    def pagar(conta: int, dias: int) -> None:
        passado(dias, lambda: ok(api.post(f"/api/financeiro/contas/{conta}/pagar", json={
            "forma_pagamento": sorte.choice(["PIX", "BOLETO", "DINHEIRO"]), "data": (hoje - timedelta(days=dias)).isoformat()})))

    def conta(n: int, vence_em: int) -> None:
        criada = max(10 - vence_em, 0) if vence_em < 10 else 0
        valor = 1_999_999_99 if n == 0 else sorte.randint(3_000, 400_000)
        c = passado(criada, lambda: ok(api.post("/api/financeiro/contas", json={
            "descricao": f"{CONTAS[n % len(CONTAS)]} {num}-{n:03d}", "valor": valor, "vencimento": (hoje + timedelta(days=vence_em)).isoformat()}), 201))
        contagem["contas"] += 1
        if vence_em < 0 and n >= 25:
            pagar(c["id"], -vence_em)

    def lancamento(dias: int) -> None:
        receita = sorte.random() < 0.25
        passado(dias, lambda: ok(api.post("/api/financeiro/lancamentos", json={
            "tipo": "RECEITA" if receita else "DESPESA", "descricao": "Serviço de entrega" if receita else sorte.choice(["Embalagens e sacolas", "Material de limpeza", "Combustível"]),
            "valor": sorte.randint(1_500, 60_000), "categoria": "Outros", "forma_pagamento": sorte.choice(["PIX", "DINHEIRO"])}), 201))
        contagem["lançamentos"] += 1

    destinos = (["CONCLUIDA"] * 50 + ["APLICADA"] * 20 + ["MANIFESTAR"] * 10 + ["PENDENTE"] * 40 + ["RASCUNHO"] * 10
                + ["CIENCIA"] * 8 + ["REJEITADA"] * 7 + ["ERRO"] * 5)
    assert len(destinos) == N_NOTAS
    sorte.shuffle(destinos)
    destinos[0] = "PENDENTE"  # a de 60 itens fica para analisar
    fila = [(dias, 1, lambda d=dias, i=itens: passado(d, lambda: vender(i))) for dias, itens in vendas]
    for n, destino in enumerate(destinos):
        recente = destino in ("PENDENTE", "RASCUNHO", "CIENCIA", "APLICADA", "ERRO")
        dias = sorte.randint(0, 25) if recente else sorte.randint(5, 85 if destino == "MANIFESTAR" else DIAS - 10)
        fila.append((dias, 0, lambda n=n, d=dias, x=destino: nota(n, d, x)))
    for dias in (sorte.randint(0, DIAS) for _ in range(N_LANCAMENTOS)):
        fila.append((dias, 2, lambda d=dias: lancamento(d)))
    for _, _, fazer in sorted(fila, key=lambda f: (-f[0], f[1])):
        fazer()
    # 25 atrasadas, 35 vencendo em 7 dias, 40 mais à frente e 50 pagas.
    for n in range(N_CONTAS):
        conta(n, -sorte.randint(1, 40) if n < 25 else sorte.randint(0, 7) if n < 60 else sorte.randint(8, 120) if n < 100 else -sorte.randint(1, DIAS - 20))

    acertar_saldos(db, ultimo_produto)
    print(", ".join(f"{k}: {v}" for k, v in contagem.items()), "→", len(ids) + sum(contagem.values()), "registros")
    print("Início:", ", ".join(f"{k}={v}" for k, v in ok(api.get("/api/inicio"))["cartoes"].items()))


if __name__ == "__main__":
    sys.exit(main("--ensaio" in sys.argv[1:], popular))
