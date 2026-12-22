"""Dados do estudo D1: histórico oficial em disco e leitura pública do perpétuo da Binance. Só leitura, sem chave e sem ordem."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import httpx
import pandas as pd

ATIVOS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
DIAS = 40
FUTUROS = "https://fapi.binance.com"
CAMINHOS_DE_LEITURA = ("/fapi/v1/klines", "/fapi/v1/fundingRate", "/futures/data/openInterestHist")
COLUNAS = ["abertura", "maxima", "minima", "fechamento", "volume", "volume_cotacao", "volume_comprador", "negocios"]
ATRASO_OI = pd.Timedelta(minutes=5)
PASTA = Path(__file__).resolve().parents[3] / "dados" / "binance_vision"


@dataclass
class Dados:
    velas: pd.DataFrame
    oi: pd.Series
    funding: pd.Series


def cortar(velas: pd.DataFrame, oi: pd.Series, funding: pd.Series, momento: pd.Timestamp, dias: int = DIAS) -> Dados:
    """Só o que existia em `momento`: vela fechada, open interest com 5 min de atraso e funding já cobrado."""
    inicio = momento - pd.Timedelta(days=dias)
    return Dados(velas[(velas.index >= inicio) & (velas.index < momento)], oi[(oi.index >= inicio) & (oi.index <= momento - ATRASO_OI)],
                 funding[(funding.index >= inicio) & (funding.index <= momento)])


class Historico:
    """Arquivos de data.binance.vision já baixados. Lê só os meses pedidos."""

    def __init__(self, pasta: Path = PASTA):
        self.pasta = Path(pasta)
        self._meses: dict = {}

    def _mes(self, ativo: str, mes: str) -> pd.DataFrame:
        if (ativo, mes) not in self._meses:
            b = pd.read_csv(self.pasta / "klines_1m" / ativo / f"{ativo}-1m-{mes}.csv")
            b.index = pd.to_datetime(b["open_time"], unit="ms", utc=True)
            b = b.rename(columns={"open": "abertura", "high": "maxima", "low": "minima", "close": "fechamento", "quote_volume": "volume_cotacao",
                                  "taker_buy_volume": "volume_comprador", "count": "negocios"})
            while len(self._meses) >= 9:
                self._meses.pop(next(iter(self._meses)))
            self._meses[(ativo, mes)] = b[COLUNAS].astype(float)
        return self._meses[(ativo, mes)]

    def velas(self, ativo: str, inicio: pd.Timestamp, fim: pd.Timestamp) -> pd.DataFrame:
        """Velas com início em [inicio, fim)."""
        meses = pd.period_range(inicio.tz_localize(None), (fim - pd.Timedelta(minutes=1)).tz_localize(None), freq="M")
        v = pd.concat([self._mes(ativo, str(m)) for m in meses])
        return v[(v.index >= inicio) & (v.index < fim)]

    def janela(self, ativo: str, momento: pd.Timestamp) -> Dados:
        inicio = momento - pd.Timedelta(days=DIAS)
        dias = [f"{d:%Y-%m-%d}" for d in (momento - pd.Timedelta(days=1), momento)]
        m = pd.concat([pd.read_csv(self.pasta / "metrics" / ativo / f"{ativo}-metrics-{d}.csv") for d in dias])
        oi = pd.Series(m["sum_open_interest"].to_numpy(float), index=pd.to_datetime(m["create_time"], utc=True)).sort_index()
        meses = [momento - pd.Timedelta(days=28), momento]
        f = pd.concat([pd.read_csv(self.pasta / "fundingRate" / ativo / f"{ativo}-fundingRate-{x:%Y-%m}.csv") for x in meses]).drop_duplicates("calc_time")
        funding = pd.Series(f["last_funding_rate"].to_numpy(float), index=pd.to_datetime(f["calc_time"], unit="ms", utc=True)).sort_index()
        return cortar(self.velas(ativo, inicio, momento), oi, funding, momento)


def velas_do_rest(linhas: list, agora: pd.Timestamp) -> pd.DataFrame:
    """Converte a resposta de klines e tira a vela que ainda não fechou."""
    if not linhas:
        return pd.DataFrame(columns=COLUNAS, index=pd.DatetimeIndex([], tz="UTC"), dtype=float)
    ms = agora.timestamp() * 1000
    linhas = [x for x in linhas if x[6] < ms]
    return pd.DataFrame([[float(x[i]) for i in (1, 2, 3, 4, 5, 7, 9, 8)] for x in linhas], columns=COLUNAS,
                        index=pd.to_datetime([x[0] for x in linhas], unit="ms", utc=True), dtype=float)


class Binance:
    """Endereços públicos do perpétuo. Uma lista fechada de caminhos de leitura: não há como enviar ordem por aqui."""

    def __init__(self, cliente: httpx.Client | None = None):
        self.cliente = cliente or httpx.Client(base_url=FUTUROS, timeout=20)
        self._velas: dict[str, pd.DataFrame] = {}

    def pedir(self, caminho: str, **parametros) -> list:
        if caminho not in CAMINHOS_DE_LEITURA:
            raise PermissionError(f"Caminho fora da lista de leitura: {caminho}")
        r = self.cliente.get(caminho, params=parametros)
        r.raise_for_status()
        return r.json()

    def velas(self, ativo: str, inicio: pd.Timestamp, agora: pd.Timestamp) -> pd.DataFrame:
        """Velas de 1 min já fechadas. Guarda o que leu e pede só o que falta."""
        tem = self._velas.get(ativo)
        if tem is None or tem.empty or tem.index[0] > inicio:
            tem, de = None, inicio
        else:
            de = tem.index[-1] + pd.Timedelta(minutes=1)
        partes = [] if tem is None else [tem]
        while de < agora.floor("1min"):
            linhas = self.pedir("/fapi/v1/klines", symbol=ativo, interval="1m", startTime=int(de.timestamp() * 1000), limit=1500)
            novas = velas_do_rest(linhas, agora)
            if novas.empty:
                break
            partes.append(novas)
            de = novas.index[-1] + pd.Timedelta(minutes=1)
            if len(linhas) < 1500:
                break
        v = pd.concat(partes) if partes else velas_do_rest([], agora)
        v = v[v.index >= agora - pd.Timedelta(days=DIAS + 2)]
        self._velas[ativo] = v
        return v[v.index >= inicio]

    def funding(self, ativo: str) -> pd.Series:
        f = self.pedir("/fapi/v1/fundingRate", symbol=ativo, limit=100)
        return pd.Series([float(x["fundingRate"]) for x in f], index=pd.to_datetime([x["fundingTime"] for x in f], unit="ms", utc=True), dtype=float)

    def janela(self, ativo: str, momento: pd.Timestamp) -> Dados:
        o = self.pedir("/futures/data/openInterestHist", symbol=ativo, period="5m", limit=100)
        oi = pd.Series([float(x["sumOpenInterest"]) for x in o], index=pd.to_datetime([x["timestamp"] for x in o], unit="ms", utc=True), dtype=float)
        agora = max(pd.Timestamp.now(tz="UTC"), momento)
        return cortar(self.velas(ativo, momento - pd.Timedelta(days=DIAS), agora), oi, self.funding(ativo), momento)
