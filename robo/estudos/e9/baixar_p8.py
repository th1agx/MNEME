"""P8: baixa velas de 1 h de câmbio e ouro (Dukascopy) e juros de 3 meses (FRED). Registro: registro_p8_varios_mercados.json.

Dados públicos, sem chave. Nenhum mês de 2026-02 em diante é baixado (confirmação e selado). Retoma de onde parou.

    uv run python estudos/e9/baixar_p8.py    # dados/p8/{velas_1h,juros}/
"""

from __future__ import annotations

import lzma
import struct
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

ULTIMO_MES = (2026, 1)
PRIMEIRO_ANO = 2010
DESTINO = Path(__file__).resolve().parents[2] / "dados" / "p8"
ESCALAS = {"EURUSD": 1e5, "GBPUSD": 1e5, "AUDUSD": 1e5, "NZDUSD": 1e5, "USDCAD": 1e5, "USDCHF": 1e5, "USDJPY": 1e3, "XAUUSD": 1e3}
JUROS = {"USD": "US", "EUR": "EZ", "GBP": "GB", "JPY": "JP", "AUD": "AU", "CAD": "CA", "CHF": "CH", "NZD": "NZ"}
MESES_DO_ASK = (1, 4, 7, 10)
REGISTRO = struct.Struct(">5if")  # segundos no mês, abertura, fechamento, mínima, máxima, volume
PARALELO = 3


def meses() -> list[tuple[int, int]]:
    return [(a, m) for a in range(PRIMEIRO_ANO, ULTIMO_MES[0] + 1) for m in range(1, 13) if (a, m) <= ULTIMO_MES]


def url(par: str, ano: int, mes: int, lado: str) -> str:
    """Na URL os meses começam em zero: janeiro é 00."""
    return f"https://datafeed.dukascopy.com/datafeed/{par}/{ano}/{mes - 1:02d}/{lado}_candles_hour_1.bi5"


def ler_mes(comprimido: bytes, par: str, ano: int, mes: int) -> list[str]:
    """Linhas `hora ISO,abertura,máxima,mínima,fechamento`. Hora sem volume é mercado fechado e fica de fora."""
    if not comprimido:
        return []
    from datetime import datetime, timedelta, timezone
    inicio, e = datetime(ano, mes, 1, tzinfo=timezone.utc), ESCALAS[par]
    return [f"{(inicio + timedelta(seconds=s)).isoformat()},{o / e},{h / e},{l / e},{c / e}"
            for s, o, c, l, h, v in REGISTRO.iter_unpack(lzma.decompress(comprimido)) if v > 0]


def baixar_um(http: httpx.Client, par: str, ano: int, mes: int, lado: str) -> str | None:
    """Devolve o nome do que falhou, ou None."""
    alvo = DESTINO / "velas_1h" / par / f"{lado}-{ano}-{mes:02d}.csv"
    if alvo.exists():
        return None
    for tentativa in range(6):
        try:
            r = http.get(url(par, ano, mes, lado))
            if r.status_code == 200:
                linhas = ler_mes(r.content, par, ano, mes)
                alvo.parent.mkdir(parents=True, exist_ok=True)
                alvo.write_text("\n".join(linhas) + "\n")
                return None
        except httpx.HTTPError:
            pass
        time.sleep(3 * (tentativa + 1))  # a fonte limita o ritmo com 503
    return alvo.name + " " + par


def baixar_juros() -> None:
    pasta = DESTINO / "juros"
    pasta.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=20, follow_redirects=True) as http:
        for moeda, pais in JUROS.items():
            alvo = pasta / f"{moeda}.csv"
            for tentativa in range(4):
                if alvo.exists():
                    break
                try:
                    r = http.get("https://fred.stlouisfed.org/graph/fredgraph.csv",
                                 params={"id": f"IR3TIB01{pais}M156N", "cosd": "2009-01-01", "coed": "2026-01-31"})
                    r.raise_for_status()
                    alvo.write_text(r.text)
                except httpx.HTTPError:
                    time.sleep(2 * (tentativa + 1))
            if not alvo.exists():
                raise RuntimeError(f"juros: falhou {moeda}")


def main() -> None:
    baixar_juros()
    print("juros ok", flush=True)
    with httpx.Client(timeout=40, follow_redirects=True) as http:
        tarefas = [(p, a, m, "BID") for p in ESCALAS for a, m in meses()]
        tarefas += [(p, a, m, "ASK") for p in ESCALAS for a, m in meses() if m in MESES_DO_ASK]
        with ThreadPoolExecutor(PARALELO) as ex:
            falhas = []
            for i, f in enumerate(ex.map(lambda t: baixar_um(http, *t), tarefas), 1):
                falhas += [f] if f else []
                if i % 200 == 0:
                    print(f"{i}/{len(tarefas)} falhas={len(falhas)}", flush=True)
    print("fim", len(tarefas), "falhas:", falhas)
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
