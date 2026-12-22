"""P9: baixa os negócios agregados (aggTrades) mensais de ETH e SOL, spot e futuro. Registro: registro_p9_fluxo_ordens.json.

Dados públicos de data.binance.vision, sem chave, cerca de 26 GB. Nenhum mês de 2026-02 em diante é baixado (confirmação e selado).
Cada arquivo é conferido com o SHA-256 publicado. Retoma de onde parou.

    uv run python estudos/e9/baixar_p9.py    # dados/p9/brutos/<mercado>-<SIMBOLO>-<AAAA-MM>.zip
"""

from __future__ import annotations

import hashlib
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

DESTINO = Path(__file__).resolve().parents[2] / "dados" / "p9" / "brutos"
MERCADOS = {"futuro": "futures/um", "spot": "spot"}
ATIVOS = ("SOLUSDT", "ETHUSDT")
MESES = ("2024-12", *(f"2025-{m:02d}" for m in range(1, 13)), "2026-01")
PARALELO = 4


def url(mercado: str, ativo: str, mes: str) -> str:
    return f"https://data.binance.vision/data/{MERCADOS[mercado]}/monthly/aggTrades/{ativo}/{ativo}-aggTrades-{mes}.zip"


def baixar(http: httpx.Client, mercado: str, ativo: str, mes: str) -> str | None:
    """Devolve o nome do que falhou, ou None. O arquivo só recebe o nome final depois de conferido."""
    alvo = DESTINO / f"{mercado}-{ativo}-{mes}.zip"
    if alvo.exists():
        return None
    parcial = alvo.with_suffix(".parcial")
    for tentativa in range(5):
        try:
            esperado = http.get(url(mercado, ativo, mes) + ".CHECKSUM").raise_for_status().text.split()[0]
            soma = hashlib.sha256()
            with http.stream("GET", url(mercado, ativo, mes)) as r, parcial.open("wb") as saida:
                r.raise_for_status()
                for pedaco in r.iter_bytes(1 << 20):
                    saida.write(pedaco)
                    soma.update(pedaco)
            if soma.hexdigest() == esperado:
                parcial.replace(alvo)
                print(f"ok {alvo.name} {alvo.stat().st_size / 1e6:.0f} MB", flush=True)
                return None
        except httpx.HTTPError as erro:
            print(f"tentativa {tentativa + 1} {alvo.name}: {erro.__class__.__name__}", flush=True)
        time.sleep(3 * (tentativa + 1))
    return alvo.name


def main() -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    tarefas = [(m, a, mes) for a in ATIVOS for mes in MESES for m in MERCADOS]
    with httpx.Client(timeout=60, follow_redirects=True) as http, ThreadPoolExecutor(PARALELO) as ex:
        falhas = [f for f in ex.map(lambda t: baixar(http, *t), tarefas) if f]
    print("fim", len(tarefas), "falhas:", falhas)
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
