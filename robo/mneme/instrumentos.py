"""Catálogo de instrumentos: uma fonte só para mercado, fontes de preço, lado da cotação e símbolos (R1.1).

Antes, cada módulo tinha a própria lista (pares com calendário, escalas da Dukascopy, símbolos do Yahoo, referência das
plataformas, ativos do Pine). Agora essas listas saem daqui com os mesmos valores; `tests/test_instrumentos.py` guarda
os valores antigos. O catálogo descreve o que existe, inclusive as aproximações: não muda nenhuma fonte.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

ARQUIVO = Path(__file__).with_name("instrumentos.json")
MERCADOS = {"cripto", "forex", "ouro"}
LADOS = {"bid", "ask", "medio", "ultimo", "indefinido"}


@dataclass(frozen=True)
class Instrumento:
    id: str  # chave do armazém de velas; não muda
    mercado: str
    tipo: str  # spot, spot_otc (Forex e metal de balcão)
    base: str
    cotacao: str
    tick: float | None  # vazio = ainda não conferido na fonte
    pip: float | None
    sessao: str  # forex_24x5, metal_eua, 24x7 (só declarado; a regra de horário ainda está em cada coletor)
    calendario: bool  # o veto de calendário econômico vale para este par
    pine: int | None  # posição no script do TradingView
    plataformas: tuple[str, ...]  # símbolos das plataformas de expiração fixa que usam esta série como referência
    fontes: dict  # uso ("historico", "ao_vivo") → {"provedor", "lado", ...}
    aproximacao: str = ""


def carregar(arquivo: Path | str = ARQUIVO) -> dict[str, Instrumento]:
    dados = json.loads(Path(arquivo).read_text(encoding="utf-8"))
    catalogo: dict[str, Instrumento] = {}
    for d in dados["instrumentos"]:
        i = Instrumento(d["id"], d["mercado"], d["tipo"], d["base"], d["cotacao"], d["tick"], d["pip"], d["sessao"],
                        bool(d["calendario"]), d["pine"], tuple(d["plataformas"]), d["fontes"], d.get("aproximacao", ""))
        if i.id in catalogo:
            raise ValueError(f"Instrumento repetido no catálogo: {i.id}")
        if i.mercado not in MERCADOS:
            raise ValueError(f"{i.id}: mercado desconhecido {i.mercado!r}")
        for uso, fonte in i.fontes.items():
            if fonte.get("lado") not in LADOS:
                raise ValueError(f"{i.id}: fonte {uso} sem lado de cotação válido")
        catalogo[i.id] = i
    return catalogo


@cache
def catalogo() -> dict[str, Instrumento]:
    return carregar()


def pares_com_calendario() -> tuple[str, ...]:
    return tuple(i.id for i in catalogo().values() if i.mercado == "forex" and i.calendario)


def escalas_dukascopy() -> dict[str, float]:
    return {i.id: float(f["escala"]) for i in catalogo().values()
            if (f := i.fontes.get("historico", {})).get("provedor") == "dukascopy"}


def simbolos_yahoo() -> dict[str, str]:
    return {i.id: f["simbolo"] for i in catalogo().values() if (f := i.fontes.get("ao_vivo", {})).get("provedor") == "yahoo"}


def referencias_de_plataforma() -> dict[str, str]:
    return {simbolo: i.id for i in catalogo().values() for simbolo in i.plataformas}


def ativos_do_pine() -> dict[str, str]:
    return {i.id: i.mercado for i in sorted((i for i in catalogo().values() if i.pine is not None), key=lambda i: i.pine)}
