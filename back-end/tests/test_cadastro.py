"""Cadastro pela tela (primeiro acesso), "Esqueci minha senha", loja, logomarca e avisos (C6)."""

from fastapi.testclient import TestClient

from tests.conftest import SENHA_TESTE, USUARIO_TESTE

CADASTRO = {"usuario": "mae", "nome": "Maria", "email": "maria@exemplo.com", "senha": "senha-forte-1",
            "nome_loja": "Agropecuária Exemplo", "cnpj_loja": "12345678000195"}


def test_cadastro_primeiro_acesso_e_so_uma_vez(client: TestClient):
    assert client.get("/api/auth/situacao").json() == {"tem_usuario": False}
    r = client.post("/api/auth/cadastro", json=CADASTRO)
    assert r.status_code == 201, r.text
    dados = r.json()
    assert len(dados["codigo_recuperacao"]) == 19 and dados["access_token"]
    assert client.get("/api/auth/situacao").json() == {"tem_usuario": True}

    client.headers["Authorization"] = f"Bearer {dados['access_token']}"
    eu = client.get("/api/auth/eu").json()
    assert eu["usuario"] == "mae" and eu["tem_codigo_recuperacao"] is True
    assert client.get("/api/config/loja").json()["nome_loja"] == "Agropecuária Exemplo"
    inicio = client.get("/api/inicio").json()
    assert inicio["primeiro_acesso"] and inicio["passos"] == {"loja": True, "margem": False, "categorias": False, "nota": False}

    # Segundo cadastro é recusado: o sistema tem um usuário só.
    assert client.post("/api/auth/cadastro", json=CADASTRO | {"usuario": "outro"}).status_code == 409
    # O e-mail também serve para entrar.
    assert client.post("/api/auth/login", data={"username": "maria@exemplo.com", "password": "senha-forte-1"}).status_code == 200


def test_cadastro_valida_campos(client: TestClient):
    assert client.post("/api/auth/cadastro", json=CADASTRO | {"senha": "curta"}).status_code == 422
    assert client.post("/api/auth/cadastro", json=CADASTRO | {"usuario": "com espaço"}).status_code == 422
    assert client.post("/api/auth/cadastro", json=CADASTRO | {"cnpj_loja": "123"}).status_code == 422


def test_esqueci_a_senha_com_codigo(client: TestClient):
    codigo = client.post("/api/auth/cadastro", json=CADASTRO).json()["codigo_recuperacao"]
    client.headers.pop("Authorization", None)

    errado = client.post("/api/auth/recuperar", json={"usuario": "mae", "codigo": "AAAA-BBBB-CCCC-DDDD", "senha_nova": "nova-senha-123"})
    assert errado.status_code == 400

    # minúsculas e sem hífen também valem
    r = client.post("/api/auth/recuperar", json={"usuario": "mae", "codigo": codigo.lower().replace("-", " "), "senha_nova": "nova-senha-123"})
    assert r.status_code == 200, r.text
    novo = r.json()["codigo_recuperacao"]
    assert novo != codigo

    assert client.post("/api/auth/login", data={"username": "mae", "password": "senha-forte-1"}).status_code == 401
    assert client.post("/api/auth/login", data={"username": "mae", "password": "nova-senha-123"}).status_code == 200
    # o código usado não vale mais
    assert client.post("/api/auth/recuperar", json={"usuario": "mae", "codigo": codigo, "senha_nova": "outra-senha-123"}).status_code == 400


def test_recuperacao_limita_tentativas(client: TestClient):
    client.post("/api/auth/cadastro", json=CADASTRO)
    corpo = {"usuario": "mae", "codigo": "AAAA-BBBB-CCCC-DDDD", "senha_nova": "nova-senha-123"}
    codigos = [client.post("/api/auth/recuperar", json=corpo).status_code for _ in range(6)]
    assert codigos == [400] * 5 + [429]


def test_novo_codigo_pede_senha(auth: TestClient):
    assert auth.get("/api/auth/eu").json()["tem_codigo_recuperacao"] is False
    assert auth.post("/api/auth/codigo-recuperacao", json={"senha_atual": "errada"}).status_code == 400
    r = auth.post("/api/auth/codigo-recuperacao", json={"senha_atual": SENHA_TESTE})
    assert r.status_code == 200 and auth.get("/api/auth/eu").json()["tem_codigo_recuperacao"] is True
    auth.headers.pop("Authorization")
    ok = auth.post("/api/auth/recuperar", json={"usuario": USUARIO_TESTE, "codigo": r.json()["codigo_recuperacao"], "senha_nova": "nova-senha-123"})
    assert ok.status_code == 200


def test_loja_endereco_logo_e_historico(auth: TestClient, tmp_path, monkeypatch):
    from app.routers import config

    monkeypatch.setattr(config, "PASTA_UPLOADS", tmp_path)
    loja = auth.put("/api/config/loja", json={"nome_loja": "Loja", "endereco_loja": "Rua A, 10 — Gaspar/SC"}).json()
    assert loja["endereco_loja"] == "Rua A, 10 — Gaspar/SC" and loja["tem_logo"] is False
    assert any(h["descricao"] == "Dados da loja alterados" for h in auth.get("/api/historico").json()["itens"])

    assert auth.post("/api/config/logo", files={"arquivo": ("x.png", b"nao e imagem", "image/png")}).status_code == 422
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 100
    assert auth.post("/api/config/logo", files={"arquivo": ("logo.png", png, "image/png")}).json()["tem_logo"] is True
    auth.headers.pop("Authorization")
    r = auth.get("/api/config/logo")  # pública: o <img> não manda token
    assert r.status_code == 200 and r.content == png


def test_preferencias_de_avisos(auth: TestClient):
    prefs = auth.get("/api/config/notificacoes").json()["avisos"]
    assert all(p["ligado"] for p in prefs)
    assert auth.put("/api/config/notificacoes", json={"desligados": ["INVENTADO"]}).status_code == 422
    r = auth.put("/api/config/notificacoes", json={"desligados": ["ESTOQUE_BAIXO"]}).json()
    assert [p["tipo"] for p in r["avisos"] if not p["ligado"]] == ["ESTOQUE_BAIXO"]

    pid = auth.post("/api/produtos", json={"nome": "Ração", "preco_venda": 1000, "estoque_minimo": 5}).json()
    assert pid
    assert "ESTOQUE_BAIXO" not in {a["tipo"] for a in auth.get("/api/avisos").json()["itens"]}


def test_margem_conta_como_passo(auth: TestClient):
    auth.put("/api/config/precos", json={"margem_global": "35", "arredondar_precos": False})
    assert auth.get("/api/inicio").json()["passos"]["margem"] is True
