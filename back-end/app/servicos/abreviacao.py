"""Aprende as abreviações dos nomes das notas com as correções da pessoa.

Exemplo: a nota traz "WHI SACHE AD ATUM 20X85G" e a pessoa cadastra como "WHISKAS SACHE ADULTO ATUM".
Comparando os dois nomes, o Pet Agro guarda WHI → WHISKAS e AD → ADULTO. No próximo produto novo com esses
pedaços ("WHI SACHE AD SALMAO"), o cadastro rápido já sugere "WHISKAS SACHE ADULTO SALMAO".

Regra para virar abreviação (para não aprender bobagem):
- a palavra da nota tem só letras, de 2 a 6, e sumiu no nome escolhido;
- no nome escolhido há uma palavra mais comprida, que não estava na nota e que COMEÇA com ela
  (sem contar acentos): WHI → WHISKAS, FILH → FILHOTE, RAC → RAÇÃO;
- a ordem das palavras é respeitada (a 2ª abreviação não volta para antes da 1ª).
"""

import re
import unicodedata

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Abreviacao

PALAVRA = re.compile(r"[^\W_]+")


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def pares(original: str, escolhido: str) -> list[tuple[str, str]]:
    """As trocas que dá para tirar de "nome da nota" → "nome escolhido"."""
    da_nota = PALAVRA.findall(original.upper())
    escolhidas = PALAVRA.findall(escolhido.upper())
    if not da_nota or not escolhidas:
        return []
    ja_na_nota, no_escolhido = set(da_nota), set(escolhidas)
    achados: list[tuple[str, str]] = []
    usado = -1  # posição da última palavra do nome escolhido usada
    for curta in da_nota:
        if not curta.isalpha() or not 2 <= len(curta) <= 6 or curta in no_escolhido:
            continue
        base = _sem_acento(curta)
        for pos in range(usado + 1, len(escolhidas)):
            longa = escolhidas[pos]
            if longa.isalpha() and len(longa) > len(curta) and longa not in ja_na_nota and _sem_acento(longa).startswith(base):
                achados.append((curta, longa))
                usado = pos
                break
    return achados


def aprender(db: Session, original: str, escolhido: str) -> list[tuple[str, str]]:
    """Grava (ou reforça) as trocas. A mais recente vence se a mesma abreviação virar outra palavra."""
    trocas = pares(original, escolhido)
    for curta, longa in trocas:
        a = db.scalar(select(Abreviacao).where(Abreviacao.curta == curta))
        if a is None:
            db.add(Abreviacao(curta=curta, longa=longa[:60], vezes=1))
        elif a.longa == longa:
            a.vezes += 1
        else:
            a.longa, a.vezes = longa[:60], 1
    return trocas


def expandir(texto: str, mapa: dict[str, str]) -> str:
    """Troca as abreviações conhecidas (palavra inteira). "AD.CARNE" vira "ADULTO CARNE"."""
    trocado = PALAVRA.sub(lambda m: mapa.get(m.group(0), m.group(0)), texto.upper())
    return re.sub(r"(?<=[^\W\d_])\.(?=[^\W\d_])", " ", trocado)
