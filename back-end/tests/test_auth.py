from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient

from app.config import get_settings
from app.models import Usuario
from tests.conftest import SENHA_TESTE, USUARIO_TESTE


def _login(client: TestClient, usuario: str, senha: str):
    return client.post("/api/auth/login", data={"username": usuario, "password": senha})


def test_health_nao_pede_login(client: TestClient):
    saude = {"status": "ok", "app": "pam-agro", "versao": "desenvolvimento", "nova_versao": None}
    assert client.get("/api/health").json() == saude


def test_login_certo_devolve_token_e_marca_acesso(client: TestClient, usuario: Usuario):
    r = _login(client, USUARIO_TESTE, SENHA_TESTE)
    assert r.status_code == 200
    assert r.json()["token_type"] == "bearer"
    assert usuario.ultimo_acesso is not None


def test_login_pelo_email(client: TestClient, usuario: Usuario):
    usuario.email = "loja@exemplo.com"
    assert _login(client, "loja@exemplo.com", SENHA_TESTE).status_code == 200


def test_senha_errada_e_usuario_inexistente_dao_a_mesma_mensagem(
    client: TestClient, usuario: Usuario
):
    for u, s in [(USUARIO_TESTE, "errada"), ("ninguem", SENHA_TESTE)]:
        r = _login(client, u, s)
        assert r.status_code == 401
        assert r.json()["detail"] == "Usuário ou senha incorretos"


def test_rota_protegida_sem_token(client: TestClient):
    assert client.get("/api/config/precos").status_code == 401


def test_token_vencido_e_recusado(client: TestClient, usuario: Usuario):
    vencido = jwt.encode(
        {"sub": str(usuario.id), "exp": datetime.now(UTC) - timedelta(minutes=1)},
        get_settings().jwt_secret,
        "HS256",
    )
    r = client.get("/api/auth/eu", headers={"Authorization": f"Bearer {vencido}"})
    assert r.status_code == 401


def test_token_com_outra_chave_e_recusado(client: TestClient, usuario: Usuario):
    falso = jwt.encode({"sub": str(usuario.id)}, "outra-chave-qualquer-com-32-bytes!", "HS256")
    r = client.get("/api/auth/eu", headers={"Authorization": f"Bearer {falso}"})
    assert r.status_code == 401


def test_eu(auth: TestClient):
    r = auth.get("/api/auth/eu")
    assert r.json()["usuario"] == USUARIO_TESTE
    assert "senha_hash" not in r.json()


def test_trocar_senha(auth: TestClient):
    r = auth.post(
        "/api/auth/trocar-senha", json={"senha_atual": "errada", "senha_nova": "nova-senha-1"}
    )
    assert r.status_code == 400

    r = auth.post(
        "/api/auth/trocar-senha",
        json={"senha_atual": SENHA_TESTE, "senha_nova": "nova-senha-1"},
    )
    assert r.status_code == 200 and r.json()["access_token"]  # sessão continua com token novo
    assert _login(auth, USUARIO_TESTE, SENHA_TESTE).status_code == 401
    assert _login(auth, USUARIO_TESTE, "nova-senha-1").status_code == 200


def test_alterar_perfil(auth):
    r = auth.put("/api/auth/eu", json={"nome": "Dona da loja", "email": "loja@exemplo.com"})
    assert r.status_code == 200 and r.json()["nome"] == "Dona da loja"
    assert auth.put("/api/auth/eu", json={"nome": "X", "email": "sem-arroba"}).status_code == 422
    assert auth.put("/api/auth/eu", json={"nome": "", "email": None}).status_code == 422
