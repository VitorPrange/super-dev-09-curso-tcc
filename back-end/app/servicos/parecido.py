"""Aviso "já existe um produto com nome parecido" para item novo da nota (ex.: "SAL MINERAL BOVINO 25KG"
na nota e "Sal mineral 25 kg" no catálogo). Assim dá para vincular em vez de cadastrar repetido."""

import re
import unicodedata
from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Produto

PALAVRAS_VAZIAS = {"de", "da", "do", "das", "dos", "com", "para", "e", "c", "p"}


def normalizar(nome: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    sem_acento = re.sub(r"(\d)[,.](\d)", r"\1\2", sem_acento)
    texto = re.sub(r"[^a-z0-9]+", " ", sem_acento)
    texto = re.sub(r"(\d+)\s+(kg|g|mg|l|lt|ml|un|m|cm)\b", r"\1\2", texto)  # "25 kg" = "25kg"
    return " ".join(p for p in texto.split() if p not in PALAVRAS_VAZIAS)


def parecido(a: str, b: str) -> float:
    na, nb = normalizar(a), normalizar(b)
    if not na or not nb:
        return 0.0
    ta, tb = set(na.split()), set(nb.split())
    comuns = len(ta & tb) / min(len(ta), len(tb))  # quase todas as palavras do nome menor aparecem no outro
    letras = SequenceMatcher(None, na, nb).ratio()  # pega erro de digitação ("racao bovna")
    return max(comuns, letras if letras >= 0.9 else 0.0)


class Catalogo:
    """Carrega os nomes uma vez por análise de nota."""

    LIMITE = 0.75

    def __init__(self, db: Session):
        self.produtos = db.execute(select(Produto.id, Produto.nome).where(Produto.ativo.is_(True))).all()

    def parecidos(self, *nomes: str | None, maximo: int = 3) -> list[tuple[int, str]]:
        notas: list[tuple[float, int, str]] = []
        for pid, nome in self.produtos:
            nota = max((parecido(n, nome) for n in nomes if n), default=0.0)
            if nota >= self.LIMITE:
                notas.append((nota, pid, nome))
        notas.sort(key=lambda t: (-t[0], t[2]))
        return [(pid, nome) for _, pid, nome in notas[:maximo]]
