"""R1.1: o catálogo de instrumentos substitui as listas espalhadas sem mudar nenhum valor.

Os literais abaixo são cópias das listas como estavam em 10/12/2026 (commit 337d4ca). Se um deles mudar,
é mudança de comportamento: precisa de decisão própria, não de ajuste neste teste.
"""

import json

import pytest

from mneme import instrumentos
from mneme.dados import dukascopy, forex_ao_vivo
from mneme.digitais import plataformas
from mneme.forex import PARES_MONITORADOS, moedas_do_par
from mneme.motor import pine

PARES_ANTES = ("EURUSD", "EURGBP", "USDJPY", "EURJPY")
ESCALAS_ANTES = {"EURUSD": 1e5, "GBPUSD": 1e5, "AUDUSD": 1e5, "NZDUSD": 1e5, "USDCAD": 1e5, "USDCHF": 1e5, "EURGBP": 1e5,
                 "USDJPY": 1e3, "EURJPY": 1e3, "GBPJPY": 1e3, "XAUUSD": 1e3}
MOEDAS_ANTES = {"EURUSD": "EURUSD=X", "EURGBP": "EURGBP=X", "USDJPY": "USDJPY=X", "EURJPY": "EURJPY=X",
                "GBPUSD": "GBPUSD=X", "USDCAD": "USDCAD=X"}
REFERENCIA_ANTES = {"EURUSD": "EURUSD", "EURGBP": "EURGBP", "USDJPY": "USDJPY", "EURJPY": "EURJPY", "GBPUSD": "GBPUSD",
                    "XAUUSD": "XAUUSD", "BTCUSD": "BTCUSDT", "BTCUSDT": "BTCUSDT", "ETHUSD": "ETHUSDT", "ETHUSDT": "ETHUSDT",
                    "SOLUSD": "SOLUSDT", "SOLUSDT": "SOLUSDT"}
PINE_ANTES = {"XAUUSD": "ouro", "EURUSD": "forex", "GBPUSD": "forex", "USDJPY": "forex", "ETHUSDT": "cripto",
              "BTCUSDT": "cripto", "SOLUSDT": "cripto"}


def test_pares_com_calendario_nao_mudaram():
    assert instrumentos.pares_com_calendario() == PARES_ANTES
    assert PARES_MONITORADOS == PARES_ANTES


def test_escalas_da_dukascopy_nao_mudaram():
    assert instrumentos.escalas_dukascopy() == ESCALAS_ANTES
    assert dukascopy.ESCALAS == ESCALAS_ANTES


def test_simbolos_do_yahoo_nao_mudaram():
    assert instrumentos.simbolos_yahoo() == MOEDAS_ANTES
    assert forex_ao_vivo.MOEDAS == MOEDAS_ANTES
    assert list(forex_ao_vivo.MOEDAS) == list(MOEDAS_ANTES)  # a ordem decide a ordem da coleta


def test_referencia_das_plataformas_nao_mudou():
    assert instrumentos.referencias_de_plataforma() == REFERENCIA_ANTES
    assert plataformas.REFERENCIA == REFERENCIA_ANTES


def test_ativos_do_pine_nao_mudaram():
    assert instrumentos.ativos_do_pine() == PINE_ANTES
    assert list(pine.ATIVOS) == list(PINE_ANTES)
    assert pine.ATIVOS == PINE_ANTES


def test_moedas_do_par_continua_igual():
    assert moedas_do_par("eur/usd") == ("EUR", "USD")
    assert moedas_do_par("GBPUSD") == ()  # fora dos pares com calendário


def test_ouro_nao_tem_fonte_ao_vivo_ate_a_r15():
    ouro = instrumentos.catalogo()["XAUUSD"]
    assert ouro.mercado == "ouro"
    assert "ao_vivo" not in ouro.fontes and ouro.aproximacao == ""


def test_paxg_e_instrumento_proprio_de_cripto():
    paxg = instrumentos.catalogo()["PAXGUSDT"]
    assert paxg.mercado == "cripto" and paxg.sessao == "24x7"
    assert paxg.fontes["ao_vivo"] == {"provedor": "binance", "lado": "ultimo", "simbolo": forex_ao_vivo.PAXG}
    assert paxg.pine is None and paxg.plataformas == ()


def test_lado_da_cotacao_e_declarado_em_toda_fonte():
    for i in instrumentos.catalogo().values():
        for uso, fonte in i.fontes.items():
            assert fonte["lado"] in instrumentos.LADOS, (i.id, uso)


def test_catalogo_recusa_id_repetido(tmp_path):
    texto = json.loads(instrumentos.ARQUIVO.read_text(encoding="utf-8"))
    texto["instrumentos"].append(texto["instrumentos"][0])
    arquivo = tmp_path / "instrumentos.json"
    arquivo.write_text(json.dumps(texto), encoding="utf-8")
    with pytest.raises(ValueError, match="repetido"):
        instrumentos.carregar(arquivo)


def test_catalogo_recusa_mercado_desconhecido(tmp_path):
    texto = json.loads(instrumentos.ARQUIVO.read_text(encoding="utf-8"))
    texto["instrumentos"][0]["mercado"] = "acoes"
    arquivo = tmp_path / "instrumentos.json"
    arquivo.write_text(json.dumps(texto), encoding="utf-8")
    with pytest.raises(ValueError, match="mercado"):
        instrumentos.carregar(arquivo)
