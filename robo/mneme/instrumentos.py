"""Catálogo de instrumentos: uma fonte só para mercado, fontes de preço, lado da cotação e símbolos (R1.1).

Antes, cada módulo tinha a própria lista (pares com calendário, escalas da Dukascopy, símbolos do Yahoo, referência das
plataformas, ativos do Pine). Agora essas listas saem daqui com os mesmos valores; `tests/test_instrumentos.py` guarda
os valores antigos. O catálogo descreve o que existe, inclusive as aproximações: não muda nenhuma fonte.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from functools import cache
from pathlib import Path
from zoneinfo import ZoneInfo

ARQUIVO = Path(__file__).with_name("instrumentos.json")
MERCADOS = {"cripto", "forex", "ouro"}
LADOS = {"bid", "ask", "medio", "ultimo", "indefinido"}
NOVA_YORK = ZoneInfo("America/New_York")
SESSOES = {"24x7", "forex_24x5", "metal_eua"}


@dataclass(frozen=True)
class Instrumento:
    id: str  # chave do armazém de velas; não muda
    mercado: str
    tipo: str  # spot, spot_otc (Forex e metal de balcão)
    base: str
    cotacao: str
    tick: float | None  # vazio = ainda não conferido na fonte
    pip: float | None
    sessao: str  # forex_24x5, metal_eua ou 24x7; a regra está em `sessao_aberta`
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
        if i.sessao not in SESSOES:
            raise ValueError(f"{i.id}: sessão desconhecida {i.sessao!r}")
        if i.mercado not in MERCADOS:
            raise ValueError(f"{i.id}: mercado desconhecido {i.mercado!r}")
        for uso, fonte in i.fontes.items():
            if fonte.get("lado") not in LADOS:
                raise ValueError(f"{i.id}: fonte {uso} sem lado de cotação válido")
        catalogo[i.id] = i
    return catalogo


def sessao_aberta(sessao: str, quando: datetime) -> bool:
    """Mercado aberto no instante, pelo relógio de Nova York (o horário de verão dos EUA muda a hora em UTC).

    - forex_24x5: de domingo 17:00 a sexta 17:00 em Nova York.
    - metal_eua: de domingo 18:00 a sexta 17:00, com pausa diária das 17:00 às 18:00.
    - 24x7: sempre.
    Feriados não estão aqui: em feriado o mercado pode abrir com pouca liquidez ou fechar mais cedo.
    """
    if sessao not in SESSOES:
        raise ValueError(f"sessão desconhecida: {sessao!r}")
    if sessao == "24x7":
        return True
    local = quando.astimezone(NOVA_YORK)
    dia, hora = local.weekday(), local.hour
    abre_domingo = 17 if sessao == "forex_24x5" else 18
    if dia == 5 or (dia == 6 and hora < abre_domingo) or (dia == 4 and hora >= 17):
        return False
    return not (sessao == "metal_eua" and hora == 17)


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
