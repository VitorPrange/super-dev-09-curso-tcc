"""Dados de demonstração para a banca, no banco do .env (pam_agro).

Usa as próprias rotas da API dentro do processo (TestClient), então passa pelas mesmas regras
da tela: preço pela margem, estoque, financeiro e histórico ficam coerentes.

Uso (na pasta back-end, com o .venv ativo e o usuário já criado por `python -m scripts.criar_usuario`):
    python -m scripts.seed_demo            # recusa se já houver notas no banco
    python -m scripts.seed_demo --forcar   # roda mesmo assim (as notas repetidas viram "duplicada")

O que fica pronto:
- loja, 6 categorias, 3 produtos do catálogo com saldo inicial;
- as 10 notas de exemplo importadas: 3 aplicadas (uma com etiquetas concluídas), 5 esperando análise,
  1 duplicada e 1 com erro;
- vendas de hoje (uma estornada), uma conta de luz manual, uma parcela paga e um lançamento manual.
"""

import os
import re
import sys
from datetime import date, timedelta

os.environ["SEFAZ_AGENDADOR"] = "0"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import func, select  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Nota, Usuario  # noqa: E402
from app.seguranca import usuario_atual  # noqa: E402
from scripts.xml_exemplo import EXEMPLOS, FARELO, MILHO, RACAO, montar  # noqa: E402

CATEGORIAS = ["RAÇÕES", "SEMENTES", "SUPLEMENTOS", "PET", "DEFENSIVOS", "GRANEL"]
# nome, código de barras, preço (centavos), categoria, saldo inicial
CATALOGO = [
    ("Ração bovina engorda 25 kg", RACAO.c_ean, 10400, "RAÇÕES", 12),
    ("Farelo de soja 10 kg", FARELO.c_ean, 5200, "RAÇÕES", 8),
    ("Milho triturado 25 kg", MILHO.c_ean, 7800, "RAÇÕES", 15),
]
# Nota → categoria dos produtos novos dela. As que não estão aqui ficam esperando análise.
APLICAR = {"01-um-item-novo.xml": "SEMENTES", "02-custo-maior.xml": "RAÇÕES", "04-com-parcelas.xml": "SUPLEMENTOS"}


def ok(r, *codigos: int) -> dict:
    if r.status_code not in (codigos or (200,)):
        raise SystemExit(f"Falhou: {r.request.method} {r.request.url.path} → {r.status_code} {r.text[:300]}")
    return r.json()


def nome_bonito(x_prod: str) -> str:
    """ "SAL MINERAL BOVINO 25KG" → "Sal mineral bovino 25 kg"."""
    return re.sub(r"(\d)(kg|g|l|ml)\b", r"\1 \2", x_prod.capitalize())


def main(forcar: bool) -> int:
    with SessionLocal() as db:
        usuario = db.scalar(select(Usuario))
        notas = db.scalar(select(func.count(Nota.id))) or 0
    if usuario is None:
        print("Nenhum usuário. Rode antes: python -m scripts.criar_usuario")
        return 1
    if notas and not forcar:
        print(f"O banco já tem {notas} nota(s). Use --forcar para rodar mesmo assim.")
        return 1

    app.dependency_overrides[usuario_atual] = lambda: usuario
    with TestClient(app) as api:
        print("Loja e categorias…")
        loja = ok(api.get("/api/config/loja"))
        ok(api.put("/api/config/loja", json=loja | {"nome_loja": loja.get("nome_loja") or "Loja de Exemplo",
                                                    "cnpj_loja": loja.get("cnpj_loja") or EXEMPLOS[0].dest}))
        existentes = {c["nome"]: c["id"] for c in ok(api.get("/api/categorias"))}
        cats = {n: existentes.get(n) or ok(api.post("/api/categorias", json={"nome": n}), 201)["id"] for n in CATEGORIAS}

        print("Catálogo…")
        for nome, ean, preco, cat, saldo in CATALOGO:
            r = api.get(f"/api/produtos/codigo/{ean}")
            pid = r.json()["id"] if r.status_code == 200 else ok(api.post("/api/produtos", json={
                "nome": nome, "codigo_barras": ean, "preco_venda": preco, "categoria_id": cats[cat]}), 201)["id"]
            ok(api.post("/api/estoque/ajuste", json={"itens": [{"produto_id": pid, "contado": saldo, "motivo": "Contagem"}],
                                                     "observacao": "Saldo inicial da demonstração", "autorizado": True}))

        print("Notas de exemplo…")
        arquivos = [(ex.arquivo, montar(ex).encode()) for ex in EXEMPLOS]
        arquivos += [("09-duplicada-do-01.xml", montar(EXEMPLOS[0]).encode()),
                     ("10-nao-e-xml.xml", "Isto é um arquivo de texto com extensão .xml.\n".encode())]
        resultado = ok(api.post("/api/notas/importar", files=[("arquivos", (n, c, "text/xml")) for n, c in arquivos]))
        por_arquivo = {r["arquivo"]: r for r in resultado}
        for r in resultado:
            print(f"  {r['arquivo']}: {r['status']}")

        for arquivo, categoria in APLICAR.items():
            nid = por_arquivo[arquivo]["nota_id"]
            if por_arquivo[arquivo]["status"] != "PRONTA":
                continue
            ok(api.get(f"/api/notas/{nid}/analise"))
            d = ok(api.get(f"/api/notas/{nid}/decisao"))
            for item in d["itens"]:
                if item.get("pendencia"):
                    ok(api.put(f"/api/notas/{nid}/itens/{item['item_id']}/escolha", json={
                        "cadastro": {"categoria_id": cats[categoria], "nome": nome_bonito(item["x_prod"])}}))
            ok(api.post(f"/api/notas/{nid}/aplicar", json={"autorizado": True}))
            print(f"  {arquivo}: aplicada")
        primeira = por_arquivo["01-um-item-novo.xml"]
        if primeira["status"] == "PRONTA":
            ok(api.post(f"/api/notas/{primeira['nota_id']}/etiquetas/todas"))
            ok(api.post(f"/api/notas/{primeira['nota_id']}/concluir"))

        print("Vendas, contas e lançamentos…")
        racao = ok(api.get(f"/api/produtos/codigo/{RACAO.c_ean}"))
        milho = ok(api.get(f"/api/produtos/codigo/{MILHO.c_ean}"))
        ok(api.post("/api/vendas", json={"itens": [{"produto_id": racao["id"], "quantidade": 2}], "forma_pagamento": "PIX"}), 201)
        ok(api.post("/api/vendas", json={"itens": [{"produto_id": milho["id"], "quantidade": 1},
                                                   {"produto_id": racao["id"], "quantidade": 1}], "forma_pagamento": "DINHEIRO"}), 201)
        errada = ok(api.post("/api/vendas", json={"itens": [{"produto_id": milho["id"], "quantidade": 3}],
                                                  "forma_pagamento": "DEBITO"}), 201)
        ok(api.post(f"/api/vendas/{errada['id']}/estornar", json={"motivo": "Quantidade digitada errada"}))

        ok(api.post("/api/financeiro/contas", json={"descricao": "Conta de luz", "valor": 22000,
                                                    "vencimento": (date.today() + timedelta(days=5)).isoformat()}), 201)
        contas = ok(api.get("/api/financeiro/contas"))["itens"]
        if contas:
            ok(api.post(f"/api/financeiro/contas/{contas[0]['id']}/pagar", json={"forma_pagamento": "BOLETO"}))
        ok(api.post("/api/financeiro/lancamentos", json={"tipo": "DESPESA", "descricao": "Embalagens e sacolas", "valor": 8600,
                                                         "categoria": "Outros", "forma_pagamento": "DINHEIRO"}), 201)
    app.dependency_overrides.clear()
    print("Pronto. Entre no sistema e confira Início, Notas fiscais e Financeiro.")
    return 0


if __name__ == "__main__":
    sys.exit(main("--forcar" in sys.argv[1:]))
