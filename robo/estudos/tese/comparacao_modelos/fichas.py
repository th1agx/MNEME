"""Fichas às cegas e checagem de números citados."""

from __future__ import annotations

import random
import re

NUMERO = re.compile(r"\d+[.,]\d+|\d{3,}")
OCULTOS = ("modelo", "braco")


def embaralhar(itens: list[dict], semente: int) -> tuple[list[dict], dict[str, dict]]:
    """Devolve as fichas sem o modelo e, à parte, a chave que liga cada ficha à origem."""
    ordem = list(itens)
    random.Random(semente).shuffle(ordem)
    chave = {f"F{i:03d}": x for i, x in enumerate(ordem, 1)}
    return [{"ficha": k} | {c: v for c, v in x.items() if c not in OCULTOS} for k, x in chave.items()], chave


def _valor(texto: str) -> float:
    return float(texto.replace(",", "."))


def inventados(texto: str, dossie: str) -> list[str]:
    existentes = {_valor(n) for n in NUMERO.findall(dossie)}
    return [n for n in NUMERO.findall(texto) if _valor(n) not in existentes]
