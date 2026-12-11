"""Velas da Binance à vista: arquivos mensais públicos, REST para o recente e WebSocket ao vivo."""

from __future__ import annotations

import csv
import io
import json
import zipfile
from datetime import datetime

import httpx
import pandas as pd

from .velas import linha, tabela

URL_REST = "https://api.binance.com/api/v3/klines"
URL_ARQUIVOS = "https://data.binance.vision/data/spot/monthly/klines"
URL_WS = "wss://stream.binance.com:9443/stream"
LIMITE_REST = 1000


def url_stream(pares: list[str]) -> str:
    return f"{URL_WS}?streams=" + "/".join(f"{par.lower()}@kline_1m" for par in pares)


def vela_do_stream(mensagem: str | bytes, agora: datetime) -> tuple[str, dict] | None:
    """Devolve (par, vela) só quando a vela fechou; a Binance também manda as atualizações da vela aberta."""
    try:
        dados = json.loads(mensagem).get("data") or {}
        k = dados["k"]
        if not k["x"]:
            return None
        return k["s"], linha(int(k["t"]), k["o"], k["h"], k["l"], k["c"], k["v"], k["q"], int(k["n"]), k["V"], agora, "ws", lado="ultimo")
    except (KeyError, TypeError, ValueError):
        return None


class FonteBinance:
    def __init__(self, cliente: httpx.Client | None = None):
        self.cliente = cliente or httpx.Client(timeout=30)

    def recentes(self, par: str, desde: datetime, agora: datetime) -> pd.DataFrame:
        """Velas fechadas de `desde` até agora, em blocos, marcadas com a hora em que chegaram."""
        inicio = int(pd.Timestamp(desde).timestamp() * 1000)
        minuto_atual = pd.Timestamp(agora).floor("min")
        linhas: list[dict] = []
        while inicio < minuto_atual.timestamp() * 1000:
            resposta = self.cliente.get(URL_REST, params={"symbol": par, "interval": "1m", "limit": LIMITE_REST, "startTime": inicio})
            resposta.raise_for_status()
            corpo = resposta.json()
            if not corpo:
                break
            for k in corpo:
                if pd.Timestamp(k[0], unit="ms", tz="UTC") < minuto_atual:
                    linhas.append(linha(int(k[0]), k[1], k[2], k[3], k[4], k[5], k[7], int(k[8]), k[9], agora, "rest", lado="ultimo"))
            inicio = int(corpo[-1][0]) + 60_000
        return tabela(linhas)

    def arquivo_mes(self, par: str, ano: int, mes: int) -> pd.DataFrame:
        """Um mês inteiro do repositório público. Vazio se o arquivo ainda não existe."""
        resposta = self.cliente.get(f"{URL_ARQUIVOS}/{par}/1m/{par}-1m-{ano}-{mes:02d}.zip", timeout=180)
        if resposta.status_code == 404:
            return tabela([])
        resposta.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(resposta.content)) as pacote:
            texto = pacote.read(pacote.namelist()[0]).decode()
        linhas = []
        for c in csv.reader(texto.splitlines()):
            if not c or not c[0].isdigit():
                continue
            abertura = int(c[0])
            # Desde 2025 os arquivos vêm em microssegundos; antes, em milissegundos.
            abertura_ms = abertura // 1000 if abertura > 10**14 else abertura
            linhas.append(linha(abertura_ms, c[1], c[2], c[3], c[4], c[5], c[7], int(c[8]), c[9], None, "arquivo", lado="ultimo"))
        return tabela(linhas)
