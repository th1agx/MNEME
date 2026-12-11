"""Moedas ao vivo, de graça e sem chave, para o motor prever Forex (em sombra enquanto a evidência não paga).

- Moedas (EUR/USD, GBP/USD, USD/JPY, USD/CAD): velas de 1 minuto do gráfico público do Yahoo. Sem volume nessa fonte.
- Ouro: o XAU/USD ainda não tem fonte ao vivo (R1.5). O PAXG da Binance (token lastreado em ouro) é coletado 24 x 7 com a
  própria chave, `PAXGUSDT`. Até 11/12/2026 ele era gravado como XAUUSD; `mneme.dados.separar_paxg` separa o que ficou.
- Só entra vela fechada. A primeira versão de cada vela fica (o armazém não reescreve). Uma fonte que falha não para as outras.

    python -m mneme.dados.forex_ao_vivo
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pandas as pd

from ..config import PASTA_DADOS
from .armazem import ArmazemVelas, agora_utc
from ..instrumentos import sessao_aberta, simbolos_yahoo
from .binance import FonteBinance
from .velas import linha, tabela

log = logging.getLogger("mneme.forex")
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{simbolo}"
MOEDAS = simbolos_yahoo()  # par → símbolo no Yahoo, na ordem da coleta (catálogo de instrumentos)
PAXG = "PAXGUSDT"  # token de ouro: instrumento de cripto próprio, nunca gravado como XAUUSD (R1.2)
JANELA = timedelta(minutes=30)
JANELA_H1_INICIAL = timedelta(days=120)
SEGUNDO_DO_CICLO = 8


def velas_yahoo(resposta: dict, agora: datetime, intervalo_min: int = 1) -> pd.DataFrame:
    """Converte candles nativos da fonte. Vela ainda aberta ou sem fechamento fica de fora.

    Máxima e mínima vão como vieram: até 11/12/2026 eram ajustadas aqui (Q3 da auditoria R1). Vela inconsistente vai para a quarentena.
    """
    r = resposta["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    linhas = []
    for i, ts in enumerate(r.get("timestamp") or []):
        o, h, low, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        duracao_s = intervalo_min * 60
        if None in (o, h, low, c) or ts % duracao_s or ts + duracao_s > agora.timestamp():
            continue
        origem = "yahoo" if intervalo_min == 1 else f"yahoo:{intervalo_min // 60}h"
        linhas.append(linha(ts * 1000, o, h, low, c, 0.0, 0.0, 0, 0.0, agora, origem))
    return tabela(linhas)


def ouro_aberto(t: datetime) -> bool:
    """Ouro à vista aberto. Até 11/12/2026 usava o horário de inverno dos EUA o ano todo (Q4 da auditoria R1); agora segue Nova York."""
    return sessao_aberta("metal_eua", t)


class ColetorForex:
    def __init__(self, armazem: ArmazemVelas, cliente: httpx.Client | None = None, binance=None, relogio=agora_utc, pasta: Path | None = None):
        self.armazem = armazem
        self.cliente = cliente or httpx.Client(timeout=20, headers={"User-Agent": "Mozilla/5.0"})
        self.binance = binance or FonteBinance()
        self.relogio = relogio
        self.batimento = Path(pasta or armazem.raiz) / "forex.batimento"
        self.armazem_h1 = ArmazemVelas(armazem.raiz, intervalo_min=60)
        self._h1_coletado_na_hora: dict[str, str] = {}

    def _moeda(self, par: str, simbolo: str, agora: datetime) -> int:
        inicio = int((agora - JANELA).timestamp())
        r = self.cliente.get(YAHOO.format(simbolo=simbolo), params={"interval": "1m", "period1": inicio, "period2": int(agora.timestamp())})
        r.raise_for_status()
        v = velas_yahoo(r.json(), agora)
        return self.armazem.gravar(par, v, agora) if not v.empty else 0

    def _h1(self, par: str, simbolo: str, agora: datetime) -> int:
        """Coleta H1 nativo. A carga inicial aquece EMA 50 com candles reais anteriores; atualiza após cada virada de hora."""
        hora = agora.strftime("%Y-%m-%dT%H")
        if self._h1_coletado_na_hora.get(par) == hora:
            return 0
        armazenadas = self.armazem_h1.ler(par)
        inicial = len(armazenadas) < 50
        # Se o processo iniciou no primeiro minuto de uma hora, espere o próximo ciclo para a fonte publicar o candle fechado.
        if not inicial and agora.minute == 0:
            return 0
        inicio = agora - (JANELA_H1_INICIAL if inicial else timedelta(days=3))
        resposta = self.cliente.get(YAHOO.format(simbolo=simbolo), params={
            "interval": "1h", "period1": int(inicio.timestamp()), "period2": int(agora.timestamp()),
        })
        resposta.raise_for_status()
        v = velas_yahoo(resposta.json(), agora, intervalo_min=60)
        self._h1_coletado_na_hora[par] = hora
        return self.armazem_h1.gravar(par, v, agora) if not v.empty else 0

    def _paxg(self, agora: datetime) -> int:
        """O token negocia 24 x 7 na Binance. Até 11/12/2026 era gravado como XAUUSD no horário do ouro; agora tem a própria chave."""
        v = self.binance.recentes(PAXG, agora - JANELA, agora)
        if v.empty:
            return 0
        v = v.assign(origem=f"binance:{PAXG}", lado="ultimo")
        return self.armazem.gravar(PAXG, tabela(v.to_dict("records")), agora)

    def ciclo(self) -> dict:
        agora = self.relogio()
        resumo = {}
        for par, simbolo in MOEDAS.items():
            try:
                resumo[par] = self._moeda(par, simbolo, agora)
            except Exception as erro:  # uma fonte fora do ar não para as outras
                resumo[par] = f"falhou: {type(erro).__name__}"
            if par in {"EURUSD", "GBPUSD", "USDJPY"}:
                try:
                    resumo[f"{par}_H1"] = self._h1(par, simbolo, agora)
                except Exception as erro:
                    resumo[f"{par}_H1"] = f"falhou: {type(erro).__name__}"
        try:
            resumo[PAXG] = self._paxg(agora)
        except Exception as erro:
            resumo[PAXG] = f"falhou: {type(erro).__name__}"
        self.batimento.parent.mkdir(parents=True, exist_ok=True)  # com o mercado fechado nada é gravado, e a pasta pode não existir
        self.batimento.write_text(json.dumps({"quando": agora.isoformat(), "resumo": resumo}), encoding="utf-8")
        return resumo


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    raiz = os.getenv("MNEME_DADOS_MERCADO", str(PASTA_DADOS / "mercado"))
    coletor = ColetorForex(ArmazemVelas(raiz))
    while True:
        time.sleep((SEGUNDO_DO_CICLO - time.time() % 60) % 60 or 60)
        log.info(json.dumps(coletor.ciclo(), ensure_ascii=False))


if __name__ == "__main__":
    main()
