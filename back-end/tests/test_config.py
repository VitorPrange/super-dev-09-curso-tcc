from fastapi.testclient import TestClient


def test_precos_padrao_da_migracao(auth: TestClient):
    # A migração liga o arredondamento; o conftest desliga para os testes contarem centavos exatos.
    assert auth.get("/api/config/precos").json() == {
        "margem_global": 30.0,
        "arredondar_precos": False,
    }


def test_salvar_precos(auth: TestClient):
    r = auth.put("/api/config/precos", json={"margem_global": 42.5, "arredondar_precos": True})
    assert r.status_code == 200
    assert auth.get("/api/config/precos").json() == {
        "margem_global": 42.5,
        "arredondar_precos": True,
    }


def test_margem_invalida(auth: TestClient):
    for margem in (-1, 1000, 10.123):
        r = auth.put(
            "/api/config/precos", json={"margem_global": margem, "arredondar_precos": False}
        )
        assert r.status_code == 422, margem


def test_loja(auth: TestClient):
    dados = {"nome_loja": "Agropecuária PAM", "cnpj_loja": "12345678000190", "contato_loja": None}
    assert auth.put("/api/config/loja", json=dados).status_code == 200
    assert auth.get("/api/config/loja").json() == dados | dict.fromkeys(
        ("cep_loja", "rua_loja", "numero_loja", "complemento_loja", "bairro_loja", "cidade_loja", "uf_loja"))


def test_cnpj_so_com_14_digitos(auth: TestClient):
    r = auth.put("/api/config/loja", json={"nome_loja": "X", "cnpj_loja": "12.345.678/0001-90"})
    assert r.status_code == 422


def test_uf_da_loja(auth: TestClient):
    r = auth.put("/api/config/loja", json={"nome_loja": "PAM", "uf_loja": "sc"})
    assert r.status_code == 200 and r.json()["uf_loja"] == "SC"
    assert auth.put("/api/config/loja", json={"nome_loja": "PAM", "uf_loja": "XX"}).status_code == 422
