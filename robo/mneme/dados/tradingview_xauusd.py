"""Recebe do Pages as velas M5 fechadas do gráfico TradingView OANDA:XAUUSD."""

from __future__ import annotations

import json
import logging
import math
import os
import signal
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pandas as pd

from ..config import PASTA_DADOS

log = logging.getLogger("mneme.tradingview_xauusd")
INTERVALO_MS = 5 * 60_000
COLUNAS = ["abertura_em", "abertura", "maxima", "minima", "fechamento", "recebido_em", "origem"]


def validar_lote(payload: dict, agora: datetime) -> pd.DataFrame:
    """Aceita somente OHLC completo da vela nativa M5. Não interpola nem divide a vela."""
    if payload.get("symbol") != "OANDA:XAUUSD" or payload.get("timeframe") != "5" or not isinstance(payload.get("candles"), list):
        raise ValueError("Resposta não corresponde a OANDA:XAUUSD M5.")
    agora_ms = int(agora.timestamp() * 1000)
    linhas = []
    anterior = -1
    for item in payload["candles"]:
        if not isinstance(item, dict):
            raise ValueError("Vela inválida.")
        # A API do Pages não repete ativo e intervalo em cada vela; quando vierem, precisam bater com o lote.
        if ("symbol" in item and item["symbol"] != "OANDA:XAUUSD") or ("timeframe" in item and str(item["timeframe"]) != "5"):
            raise ValueError("Vela de outro ativo ou intervalo dentro do lote OANDA:XAUUSD M5.")
        tempo = item.get("time")
        valores = [item.get("open"), item.get("high"), item.get("low"), item.get("close")]
        if (not isinstance(tempo, int) or isinstance(tempo, bool) or tempo < 0 or tempo % INTERVALO_MS
                or tempo + INTERVALO_MS > agora_ms or tempo <= anterior):
            raise ValueError("Horário ou ordem das velas inválido.")
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0 for v in valores):
            raise ValueError("OHLC deve conter preços positivos.")
        abertura, maxima, minima, fechamento = map(float, valores)
        if maxima < max(abertura, fechamento, minima) or minima > min(abertura, fechamento, maxima):
            raise ValueError("OHLC incoerente.")
        if item.get("source") != "OANDA:XAUUSD":
            raise ValueError("Origem inesperada.")
        linhas.append({"abertura_em": pd.Timestamp(tempo, unit="ms", tz="UTC"), "abertura": abertura, "maxima": maxima,
                       "minima": minima, "fechamento": fechamento, "recebido_em": pd.Timestamp(agora),
                       "origem": "tradingview:OANDA:XAUUSD"})
        anterior = tempo
    result = pd.DataFrame(linhas, columns=COLUNAS)
    if not result.empty:
        result["abertura_em"] = pd.to_datetime(result["abertura_em"], utc=True)
        result["recebido_em"] = pd.to_datetime(result["recebido_em"], utc=True)
    return result


class ArmazemOanda5m:
    """Armazenamento nativo separado do arquivo de velas M1 do mercado."""

    def __init__(self, raiz: Path | str):
        self.raiz = Path(raiz) / "velas_5m" / "OANDA_XAUUSD"

    def ler(self, desde: datetime | None = None) -> pd.DataFrame:
        arquivos = sorted(self.raiz.glob("*.parquet")) if self.raiz.exists() else []
        if not arquivos:
            return pd.DataFrame(columns=COLUNAS).set_index("abertura_em")
        velas = pd.concat([pd.read_parquet(arquivo) for arquivo in arquivos], ignore_index=True)
        velas = velas.drop_duplicates("abertura_em", keep="first").sort_values("abertura_em").set_index("abertura_em")
        if desde is not None:
            velas = velas.loc[velas.index >= pd.Timestamp(desde)]
        return velas

    def ultima_abertura_ms(self) -> int | None:
        velas = self.ler()
        return None if velas.empty else int(pd.Timestamp(velas.index[-1]).timestamp() * 1000)

    def gravar(self, velas: pd.DataFrame) -> int:
        if velas.empty:
            return 0
        novas = 0
        for dia, grupo in velas.groupby(velas["abertura_em"].dt.strftime("%Y-%m-%d")):
            caminho = self.raiz / f"{dia}.parquet"
            existentes = pd.read_parquet(caminho) if caminho.exists() else pd.DataFrame(columns=COLUNAS)
            junta = pd.concat([existentes, grupo], ignore_index=True).drop_duplicates("abertura_em", keep="first").sort_values("abertura_em")
            quantidade = len(junta) - len(existentes)
            if quantidade:
                caminho.parent.mkdir(parents=True, exist_ok=True)
                temporario = caminho.with_suffix(".tmp")
                junta[COLUNAS].to_parquet(temporario, index=False, compression="zstd")
                os.replace(temporario, caminho)
                novas += quantidade
        return novas


class ColetorTradingView:
    def __init__(self, armazem: ArmazemOanda5m, url: str, segredo: str, cliente: httpx.Client | None = None,
                 relogio=lambda: datetime.now(timezone.utc), pasta: Path | None = None):
        if not url.startswith("https://") or not segredo:
            raise ValueError("Configure o endereço HTTPS do MNEME e a credencial de leitura.")
        self.armazem, self.url, self.segredo = armazem, url, segredo
        self.cliente = cliente or httpx.Client(timeout=10)
        self.relogio, self.pasta = relogio, Path(pasta or armazem.raiz.parent)
        self.batimento = self.pasta / "tradingview_xauusd.batimento"

    def ciclo(self) -> int:
        agora = self.relogio()
        cursor = self.armazem.ultima_abertura_ms()
        if cursor is None:
            cursor = int((agora - timedelta(hours=24)).timestamp() * 1000)
        resposta = self.cliente.get(self.url, params={"after": cursor}, headers={"Authorization": f"Bearer {self.segredo}"})
        resposta.raise_for_status()
        velas = validar_lote(resposta.json(), agora)
        gravadas = self.armazem.gravar(velas)
        self.batimento.parent.mkdir(parents=True, exist_ok=True)
        self.batimento.write_text(json.dumps({"quando": agora.isoformat(), "novas": gravadas}), encoding="utf-8")
        return gravadas


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    raiz = Path(os.getenv("MNEME_DADOS_MERCADO", str(PASTA_DADOS / "mercado")))
    url, segredo = os.getenv("MNEME_TRADINGVIEW_CANDLES_URL", ""), os.getenv("MNEME_TRADINGVIEW_READ_SECRET", "")
    coletor = ColetorTradingView(ArmazemOanda5m(raiz), url, segredo) if url and segredo else None
    parar = {"sim": False}
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: parar.update(sim=True))
    if not url or not segredo:
        log.warning("Fonte OANDA:XAUUSD M5 aguardando configuração das credenciais.")
    while not parar["sim"]:
        if coletor:
            try:
                novas = coletor.ciclo()
                if novas:
                    log.info("Recebidas %d velas OANDA:XAUUSD M5.", novas)
            except Exception as erro:
                log.error("Coleta TradingView falhou: %s", type(erro).__name__)
        time.sleep(15)


if __name__ == "__main__":
    main()
