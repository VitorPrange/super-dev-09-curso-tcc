"""Endereço pelo CEP, no ViaCEP (serviço público e gratuito). Só o CEP sai do computador da loja."""

import json
import logging
import urllib.request
from dataclasses import dataclass

from app.servicos.atualizacao import contexto_tls

log = logging.getLogger("pam.cep")


class ErroCep(Exception):
    """O ViaCEP não respondeu. Mensagem pronta para a tela."""


@dataclass(frozen=True)
class Endereco:
    rua: str  # vazia (e o bairro também) quando o CEP é da cidade inteira
    bairro: str
    cidade: str
    uf: str


def _baixar(cep: str) -> bytes:
    pedido = urllib.request.Request(f"https://viacep.com.br/ws/{cep}/json/", headers={"User-Agent": "PAM-Agro"})
    with urllib.request.urlopen(pedido, timeout=8, context=contexto_tls()) as r:
        return r.read(100_000)


def buscar(cep: str) -> Endereco | None:
    """`cep` com 8 dígitos. None se ele não existe."""
    try:
        dados = json.loads(_baixar(cep))
        if dados.get("erro"):
            return None
        return Endereco(dados.get("logradouro") or "", dados.get("bairro") or "", dados["localidade"], dados["uf"])
    except (OSError, ValueError, AttributeError, KeyError) as e:
        log.info("Sem resposta do ViaCEP: %s", e)
        raise ErroCep("Não consegui buscar o CEP agora. Preencha o endereço à mão.") from e
