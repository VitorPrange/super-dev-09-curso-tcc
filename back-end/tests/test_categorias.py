from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Produto


def _criar(auth: TestClient, nome: str) -> dict:
    r = auth.post("/api/categorias", json={"nome": nome})
    assert r.status_code == 201, r.text
    return r.json()


def test_criar_e_listar_em_ordem(auth: TestClient):
    _criar(auth, "Sementes")
    _criar(auth, "Alimento")
    nomes = [c["nome"] for c in auth.get("/api/categorias").json()]
    assert nomes == ["ALIMENTO", "SEMENTES"]


def test_nome_repetido_ignora_maiusculas_e_acentos(auth: TestClient):
    _criar(auth, "Fertilizantes")
    for nome in ("fertilizantes", "  Fertilizantes  ", "Fertilizántes"):
        r = auth.post("/api/categorias", json={"nome": nome})
        assert r.status_code == 409, nome
        assert r.json()["detail"] == "Já existe uma categoria com esse nome"


def test_nome_sempre_em_maiusculas(auth: TestClient):
    assert _criar(auth, "  ração animal ")["nome"] == "RAÇÃO ANIMAL"
    c = _criar(auth, "pet")
    assert auth.put(f"/api/categorias/{c['id']}", json={"nome": "Pet Shop"}).json()["nome"] == "PET SHOP"
    assert auth.post("/api/categorias", json={"nome": "PET SHOP"}).status_code == 409


def test_nome_vazio(auth: TestClient):
    assert auth.post("/api/categorias", json={"nome": "   "}).status_code == 422


def test_renomear_e_desativar(auth: TestClient):
    c = _criar(auth, "Suplemento")
    r = auth.put(f"/api/categorias/{c['id']}", json={"nome": "Suplementos"})
    assert r.json()["nome"] == "SUPLEMENTOS"

    auth.put(f"/api/categorias/{c['id']}", json={"ativa": False})
    assert auth.get("/api/categorias").json() == []
    inativas = auth.get("/api/categorias", params={"incluir_inativas": True}).json()
    assert inativas[0]["ativa"] is False


def test_renomear_para_nome_existente(auth: TestClient):
    _criar(auth, "Alimento")
    c = _criar(auth, "Equipamento")
    r = auth.put(f"/api/categorias/{c['id']}", json={"nome": "Alimento"})
    assert r.status_code == 409


def test_excluir_vazia(auth: TestClient):
    c = _criar(auth, "Temporária")
    assert auth.delete(f"/api/categorias/{c['id']}").status_code == 204
    assert auth.delete(f"/api/categorias/{c['id']}").status_code == 404


def test_categoria_com_produtos_nao_e_excluida(auth: TestClient, db: Session):
    c = _criar(auth, "Alimento")
    db.add(Produto(nome="Ração 25 kg", categoria_id=c["id"], preco_venda=12990))
    db.flush()

    assert auth.get("/api/categorias").json()[0]["qtd_produtos"] == 1
    r = auth.delete(f"/api/categorias/{c['id']}")
    assert r.status_code == 409
    assert r.json()["detail"] == "Categoria com produtos não pode ser excluída"
