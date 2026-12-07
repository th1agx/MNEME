from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest
import httpx

from mneme.dados.tradingview_xauusd import ArmazemOanda5m, ColetorTradingView, validar_lote


AGORA = datetime(2026, 11, 24, 15, 5, tzinfo=timezone.utc)
VELA = {"time": int((AGORA - timedelta(minutes=5)).timestamp() * 1000), "open": 2650.0, "high": 2652.0,
        "low": 2649.0, "close": 2651.0, "source": "OANDA:XAUUSD"}


def test_valida_lote_preserva_ohlc_nativo_m5_e_origem():
    velas = validar_lote({"symbol": "OANDA:XAUUSD", "timeframe": "5", "candles": [VELA]}, AGORA)
    assert len(velas) == 1
    assert velas.iloc[0][["abertura", "maxima", "minima", "fechamento"]].tolist() == [2650, 2652, 2649, 2651]
    assert velas.iloc[0]["origem"] == "tradingview:OANDA:XAUUSD"
    assert velas.iloc[0]["abertura_em"] == pd.Timestamp(VELA["time"], unit="ms", tz="UTC")


@pytest.mark.parametrize("alteracao", [
    {"symbol": "BINANCE:XAUUSD"}, {"timeframe": "1"}, {"time": int(AGORA.timestamp() * 1000)},
    {"high": 2649}, {"low": 2651}, {"open": -1}, {"open": float("inf")}, {"source": "proxy"},
])
def test_valida_lote_recusa_ativo_intervalo_ou_ohlc_incorretos(alteracao):
    vela = {**VELA, **alteracao}
    with pytest.raises(ValueError):
        validar_lote({"symbol": "OANDA:XAUUSD", "timeframe": "5", "candles": [vela]}, AGORA)


def test_armazem_grava_velas_m5_sem_dividir_ou_reescrever(tmp_path):
    armazem = ArmazemOanda5m(tmp_path)
    entrada = validar_lote({"symbol": "OANDA:XAUUSD", "timeframe": "5", "candles": [VELA]}, AGORA)
    assert armazem.gravar(entrada) == 1
    assert armazem.gravar(entrada.assign(fechamento=9999)) == 0
    gravadas = armazem.ler()
    assert len(gravadas) == 1
    assert gravadas.iloc[0]["fechamento"] == 2651
    assert armazem.ultima_abertura_ms() == VELA["time"]
    assert list((tmp_path / "velas_5m" / "OANDA_XAUUSD").glob("*.parquet"))


def test_coletor_autenticado_baixa_e_grava_velas(tmp_path):
    chamadas = []

    def responder(request):
        chamadas.append(request)
        return httpx.Response(200, json={"symbol": "OANDA:XAUUSD", "timeframe": "5", "candles": [VELA]})

    armazem = ArmazemOanda5m(tmp_path / "mercado")
    coletor = ColetorTradingView(armazem, "https://mneme.example/api/market/tradingview", "read-key",
                                httpx.Client(transport=httpx.MockTransport(responder)), relogio=lambda: AGORA,
                                pasta=tmp_path)
    assert coletor.ciclo() == 1
    assert chamadas[0].headers["authorization"] == "Bearer read-key"
    assert chamadas[0].url.params["after"] == str(int((AGORA - timedelta(hours=24)).timestamp() * 1000))
    assert armazem.ler().iloc[0]["origem"] == "tradingview:OANDA:XAUUSD"
    assert (tmp_path / "tradingview_xauusd.batimento").exists()
