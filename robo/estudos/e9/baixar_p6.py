"""P6: baixa klines diárias de todos os perpétuos USDT-M (inclusive retirados) e o funding de uma lista. Registro: registro_p6_carteira.json.

Dados públicos de data.binance.vision, sem chave. Nenhum mês de 2026-02 em diante é baixado (confirmação e selado).

    uv run python estudos/e9/baixar_p6.py klines             # dados/binance_vision/p6/klines_1d/<SIMBOLO>.csv
    uv run python estudos/e9/baixar_p6.py funding A B C ...  # dados/binance_vision/p6/funding/<SIMBOLO>.csv
"""

from __future__ import annotations

import io
import re
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

LISTA = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
BASE = "https://data.binance.vision"
ULTIMO_MES = "2026-01"
DESTINO = Path(__file__).resolve().parents[2] / "dados" / "binance_vision" / "p6"
FORA = {"USDC", "BUSD", "TUSD", "FDUSD", "DAI", "USDP", "USDE", "EUR", "BTCDOM", "DEFI", "FOOTBALL", "BLUEBIRD", "USD1", "RLUSD", "PYUSD"}
PARALELO = 8


def simbolos_validos(nomes: list[str]) -> list[str]:
    """Perpétuos em USDT, sem vencimento, sem stablecoin nem índice."""
    return sorted(n for n in nomes if n.endswith("USDT") and "_" not in n and n[:-4] not in FORA)


def meses_permitidos(arquivos: list[str]) -> list[str]:
    meses = {m.group(1) for a in arquivos if (m := re.search(r"-(\d{4}-\d{2})\.zip$", a))}
    return sorted(m for m in meses if m <= ULTIMO_MES)


def _listar(http: httpx.Client, prefixo: str, chave: str) -> list[str]:
    """Lista paginada do repositório (pastas ou arquivos)."""
    saida, marcador = [], ""
    while True:
        r = http.get(LISTA, params={"delimiter": "/", "prefix": prefixo, "marker": marcador})
        r.raise_for_status()
        saida += re.findall(rf"<{chave}>([^<]+)</{chave}>", r.text)
        if "<IsTruncated>true" not in r.text:
            return saida
        marcador = re.search(r"<NextMarker>([^<]+)", r.text).group(1)


def _zip_csv(http: httpx.Client, url: str) -> str | None:
    for tentativa in range(4):
        try:
            r = http.get(url)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(r.content)) as z:
                return z.read(z.namelist()[0]).decode()
        except (httpx.HTTPError, zipfile.BadZipFile):
            time.sleep(2 * (tentativa + 1))
    raise RuntimeError(f"falhou: {url}")


def _um_simbolo(http: httpx.Client, tipo: str, simbolo: str) -> tuple[str, int]:
    pasta = {"klines": f"data/futures/um/monthly/klines/{simbolo}/1d/", "funding": f"data/futures/um/monthly/fundingRate/{simbolo}/"}[tipo]
    alvo = DESTINO / ("klines_1d" if tipo == "klines" else "funding") / f"{simbolo}.csv"
    if alvo.exists():
        return simbolo, -1
    meses = meses_permitidos([a.rsplit("/", 1)[-1] for a in _listar(http, pasta, "Key")])
    nome = f"{simbolo}-1d" if tipo == "klines" else f"{simbolo}-fundingRate"
    partes = [t for m in meses if (t := _zip_csv(http, f"{BASE}/{pasta}{nome}-{m}.zip"))]
    linhas = [l for t in partes for l in t.splitlines() if l and l[0].isdigit()]  # sem cabeçalho
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_text("\n".join(linhas) + "\n")
    return simbolo, len(meses)


def baixar(tipo: str, simbolos: list[str] | None = None) -> None:
    with httpx.Client(timeout=60, follow_redirects=True) as http:
        if simbolos is None:
            pastas = _listar(http, "data/futures/um/monthly/klines/", "Prefix")
            simbolos = simbolos_validos([p.rstrip("/").rsplit("/", 1)[-1] for p in pastas[1:]])
        print(f"{tipo}: {len(simbolos)} símbolos", flush=True)
        with ThreadPoolExecutor(PARALELO) as ex:
            for i, (s, n) in enumerate(ex.map(lambda s: _um_simbolo(http, tipo, s), simbolos), 1):
                if i % 50 == 0 or i == len(simbolos):
                    print(f"{i}/{len(simbolos)} {s} {n}", flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["klines"]:
        baixar("klines")
    elif sys.argv[1:2] == ["funding"] and len(sys.argv) > 2:
        baixar("funding", sys.argv[2:])
    else:
        raise SystemExit(__doc__)
