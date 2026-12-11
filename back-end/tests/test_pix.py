from fastapi.testclient import TestClient

from app.servicos.pix import crc16, normalizar_chave, payload


def test_crc_do_exemplo_do_manual_do_bcb():
    s = ("00020126580014br.gov.bcb.pix0136123e4567-e12b-12d1-a456-4266554400005204000053039865802BR"
         "5913Fulano de Tal6008BRASILIA62070503***6304")
    assert crc16(s) == "1D3D"


def test_payload_com_valor_e_sem_acento():
    texto = payload("+5547999990000", "Agropecuária PAM", "São José", 2800)
    assert "0014br.gov.bcb.pix0114+5547999990000" in texto
    assert "540528.00" in texto  # campo 54, valor
    assert "5916AGROPECUARIA PAM" in texto and "6008SAO JOSE" in texto
    assert texto[-8:-4] == "6304" and crc16(texto[:-4]) == texto[-4:]


def test_payload_sem_valor_nao_tem_campo_54():
    assert "5303986" + "5802BR" in payload("12345678901", "X", "Y", 0)


def test_normaliza_chaves():
    assert normalizar_chave("CPF", "123.456.789-01") == "12345678901"
    assert normalizar_chave("CNPJ", "12.345.678/0001-90") == "12345678000190"
    assert normalizar_chave("TELEFONE", "(47) 99999-0000") == "+5547999990000"
    assert normalizar_chave("EMAIL", " Loja@PAM.com ") == "loja@pam.com"
    assert normalizar_chave("ALEATORIA", "123E4567-E89B-12D3-A456-426614174000") == "123e4567-e89b-12d3-a456-426614174000"


def test_config_pix_e_cobranca(auth: TestClient):
    assert auth.get("/api/config/pix/cobranca", params={"valor": 2800}).status_code == 404
    r = auth.put("/api/config/pix", json={"pix_tipo_chave": "CPF", "pix_chave": "123.456.789-01",
                                          "pix_nome": "Agropecuária PAM Gaspar Ltda e Cia", "pix_cidade": "Gaspar"})
    assert r.status_code == 200, r.text
    assert r.json() == {"pix_tipo_chave": "CPF", "pix_chave": "12345678901",
                        "pix_nome": "AGROPECUARIA PAM GASPAR L", "pix_cidade": "GASPAR"}
    c = auth.get("/api/config/pix/cobranca", params={"valor": 2800}).json()
    assert "540528.00" in c["copia_e_cola"] and c["imagem"].startswith("data:image/png;base64,")
    assert any(h["descricao"] == "Dados do Pix alterados" for h in auth.get("/api/historico").json()["itens"])


def test_config_pix_invalida(auth: TestClient):
    assert auth.put("/api/config/pix", json={"pix_tipo_chave": "CPF", "pix_chave": "123",
                                             "pix_nome": "A", "pix_cidade": "B"}).status_code == 422
    assert auth.put("/api/config/pix", json={"pix_tipo_chave": "EMAIL", "pix_chave": "a@b.com"}).status_code == 422
    assert auth.put("/api/config/pix", json={}).status_code == 200  # tudo vazio = Pix desligado
