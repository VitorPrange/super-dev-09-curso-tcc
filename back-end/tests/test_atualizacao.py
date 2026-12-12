import hashlib
import io
import json
import urllib.error
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.servicos import atualizacao as at

PROGRAMA = b"MZ instalador de mentira" * 1000


@pytest.fixture(autouse=True)
def limpo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(at, "PASTA", tmp_path)
    monkeypatch.setattr(at, "RESULTADO", tmp_path / "resultado.json")
    monkeypatch.setattr(at, "VERSAO", "1.9.0")
    monkeypatch.setattr(at, "estado", at.Estado())


def release(numero: str = "1.10.0", conteudo: bytes = PROGRAMA, **troca) -> dict:
    return {
        "versao": numero, "tamanho": len(conteudo), "sha256": hashlib.sha256(conteudo).hexdigest(), "novidades": "Novidades",
    } | troca


def responde(monkeypatch: pytest.MonkeyPatch, *respostas):
    fila = list(respostas)

    def abrir(url, aceitar):
        r = fila.pop(0)
        if isinstance(r, Exception):
            raise r
        return io.BytesIO(r if isinstance(r, bytes) else json.dumps(r).encode())

    monkeypatch.setattr(at, "_abrir", abrir)


@pytest.mark.parametrize(("texto", "n"), [
    ("v1.10.2", (1, 10, 2)), ("1.0.0", (1, 0, 0)), ("v1.0", None), ("v1.0.0-beta", None), ("", None), ("desenvolvimento", None),
])
def test_numeros(texto, n):
    assert at.numeros(texto) == n


@pytest.mark.parametrize(("numero", "aparece"), [("1.10.0", True), ("1.9.0", False), ("1.8.9", False), ("2.0.0", True)])
def test_so_avisa_versao_mais_nova(monkeypatch, numero, aparece):
    responde(monkeypatch, release(numero))
    at.verificar()
    assert (at.estado.disponivel is not None) is aparece
    assert at.estado.verificado_em


@pytest.mark.parametrize("troca", [
    {"sha256": None}, {"sha256": "123"}, {"tamanho": 0}, {"tamanho": "10"}, {"tamanho": 1 << 40}, {"versao": "2.0.0-beta"},
    {"versao": "../../x"},
])
def test_publicacao_que_nao_serve_e_ignorada(monkeypatch, troca):
    responde(monkeypatch, release(**troca))
    at.verificar()
    assert at.estado.disponivel is None


def test_so_baixa_do_repositorio_do_pam():
    assert at.ler_publicada(release(url="https://exemplo.com/x.exe")).url == (
        "https://github.com/VitorPrange/super-dev-09-curso-tcc/releases/download/v1.10.0/Instalar-PAM-Agro-1.10.0.exe")


@pytest.mark.parametrize("falha", [
    urllib.error.URLError("sem rede"), TimeoutError(), b"<html>login do wi-fi</html>", b"[]",
    urllib.error.HTTPError("", 403, "limite", {}, None), urllib.error.HTTPError("", 500, "", {}, None),
])
def test_sem_resposta_mantem_o_que_ja_sabia(monkeypatch, falha):
    responde(monkeypatch, release(), falha, falha)
    at.verificar()
    with pytest.raises(at.ErroAtualizacao):
        at.verificar()
    at.verificar_em_segundo_plano()  # o agendador não quebra
    assert at.estado.disponivel and at.estado.disponivel.numero == "1.10.0"


def test_nenhuma_versao_publicada(monkeypatch):
    responde(monkeypatch, urllib.error.HTTPError("", 404, "", {}, None))
    at.verificar()
    assert at.estado.disponivel is None


def test_download_bom_e_reaproveitado(monkeypatch, tmp_path: Path):
    v = at.ler_publicada(release())
    (tmp_path / "Instalar-PAM-Agro-1.8.0.exe").write_bytes(b"velho")
    responde(monkeypatch, PROGRAMA)
    assert at.baixar(v).read_bytes() == PROGRAMA
    assert at.baixar(v).name == "Instalar-PAM-Agro-1.10.0.exe"  # sem baixar de novo
    assert [a.name for a in tmp_path.iterdir()] == ["Instalar-PAM-Agro-1.10.0.exe"]


@pytest.mark.parametrize("veio", [PROGRAMA[:-1], PROGRAMA + b"x", b"X" + PROGRAMA[1:], b"", ConnectionResetError()])
def test_download_ruim_nao_fica_no_disco(monkeypatch, tmp_path: Path, veio):
    responde(monkeypatch, veio)
    with pytest.raises(at.ErroAtualizacao, match="Nada foi alterado"):
        at.baixar(at.ler_publicada(release()))
    assert list(tmp_path.iterdir()) == []


def test_pouco_espaco(monkeypatch):
    monkeypatch.setattr(at, "ESPACO_MINIMO", 1 << 60)
    with pytest.raises(at.ErroAtualizacao, match="espaço"):
        at.baixar(at.ler_publicada(release()))


def test_permissao_negada_libera_para_tentar_de_novo(monkeypatch):
    def negar(_):
        raise at.ErroAtualizacao("A permissão do Windows não foi dada.")

    responde(monkeypatch, PROGRAMA)
    monkeypatch.setattr(at, "_instalar", negar)
    at._atualizar(at.ler_publicada(release()))
    assert at.estado.fase == "parado" and "permissão" in at.estado.erro


def test_apaga_so_os_instaladores_ja_usados(tmp_path: Path):
    for n in ("1.8.0", "1.9.0", "1.10.0"):
        (tmp_path / f"Instalar-PAM-Agro-{n}.exe").touch()
    at.limpar_instalados()
    assert [a.name for a in tmp_path.iterdir()] == ["Instalar-PAM-Agro-1.10.0.exe"]


def test_resultado_ilegivel_nao_quebra_a_tela():
    assert at.ultimo_resultado() is None
    at.RESULTADO.write_text("{", encoding="utf-8")
    assert at.ultimo_resultado() is None
    at.RESULTADO.write_text('{"ok": false, "versao": "1.0.1", "mensagem": "Falhou"}', encoding="utf-8")
    assert at.ultimo_resultado() == {"ok": False, "versao": "1.0.1", "mensagem": "Falhou"}


def test_rotas(client: TestClient, auth: TestClient):
    r = auth.get("/api/sistema")
    assert r.status_code == 200 and r.json()["instalado"] is False
    assert auth.post("/api/sistema/atualizar").status_code == 409  # em desenvolvimento, é pelo Git


def test_rotas_pedem_login(client: TestClient):
    assert client.get("/api/sistema").status_code == 401
    assert client.post("/api/sistema/atualizar").status_code == 401
