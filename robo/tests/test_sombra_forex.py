from __future__ import annotations

import csv
import json

import pandas as pd
import pytest

from mneme.motor.diario import Diario
from mneme.motor.sombra_forex import (CarteirasSombraForex, avaliar_regime_m15, avaliar_tendencia_h1,
                                      classificar_dolar, consenso_usd_m15, relatorio_csv)


def candles_h1(precos: list[float], inicio="2026-12-01T00:00:00Z") -> pd.DataFrame:
    indice = pd.date_range(inicio, periods=len(precos), freq="1h")
    return pd.DataFrame({"fechamento": precos, "recebido_em": indice + pd.Timedelta(hours=1)}, index=indice)


def candles_m1(inicio: str, precos: list[float]) -> pd.DataFrame:
    indice = pd.date_range(inicio, periods=len(precos), freq="1min")
    fechamento = pd.Series(precos, index=indice)
    return pd.DataFrame({"abertura": fechamento.shift().fillna(fechamento.iloc[0]),
                         "maxima": fechamento + 0.0001, "minima": fechamento - 0.0001,
                         "fechamento": fechamento, "recebido_em": indice + pd.Timedelta(minutes=1)}, index=indice)


def test_tendencia_h1_usa_apenas_candles_fechados_e_recebidos_na_entrada():
    h1 = candles_h1([1.0] * 50 + [1.1, 9.0])
    entrada = pd.Timestamp("2026-12-03T03:30:00Z")

    r = avaliar_tendencia_h1(h1, entrada, 50)

    assert r["tendencia"] == "alta"
    assert r["fechamento"] == pytest.approx(1.1)
    assert r["ema"] == pytest.approx(1.0 + (1.1 - 1.0) * (2 / 51), abs=1e-8)


def test_tendencia_h1_fica_indisponivel_sem_50_candles_validos():
    h1 = candles_h1([1.1] * 49)
    entrada = pd.Timestamp("2026-12-03T05:30:00Z")

    r = avaliar_tendencia_h1(h1, entrada, 50)

    assert r["tendencia"] == "indisponivel"
    assert r["motivo"]


def test_tendencia_h1_ignora_candle_fechado_depois_da_entrada():
    h1 = candles_h1([1.0] * 50 + [1.2])
    h1.loc[h1.index[-1], "recebido_em"] = pd.Timestamp("2026-12-03T03:30:00Z")
    entrada = pd.Timestamp("2026-12-03T03:00:00Z")

    r = avaliar_tendencia_h1(h1, entrada, 50)

    assert r["tendencia"] == "neutra"
    assert r["fechamento"] == 1.0


@pytest.mark.parametrize(
    ("ativo", "direcao", "esperado"),
    [("USDJPY", 1, "USD alta"), ("USDJPY", -1, "USD baixa"),
     ("EURUSD", -1, "USD alta"), ("GBPUSD", -1, "USD alta"),
     ("EURUSD", 1, "USD baixa"), ("GBPUSD", 1, "USD baixa")],
)
def test_classifica_direcao_do_dolar(ativo, direcao, esperado):
    assert classificar_dolar(ativo, direcao) == esperado


def test_consenso_usd_m15_exige_dois_pares_concordando():
    inicio, entrada = "2026-12-03T00:00:00Z", pd.Timestamp("2026-12-03T06:00:00Z")
    velas = {
        "EURUSD": candles_m1(inicio, list(reversed([1.0 + i * 0.0001 for i in range(360)]))),
        "GBPUSD": candles_m1(inicio, list(reversed([1.2 + i * 0.0001 for i in range(360)]))),
        "USDJPY": candles_m1(inicio, [150.0 + i * 0.01 for i in range(360)]),
    }

    leitura = consenso_usd_m15(velas, entrada)

    assert leitura == {"direcao_usd": "USD alta", "votos": 3, "pares": 3}


def test_regime_m15_reconhece_tendencia_de_alta_so_com_velas_fechadas():
    entrada = pd.Timestamp("2026-12-03T06:00:00Z")
    velas = candles_m1("2026-12-03T00:00:00Z", [1.0 + i * 0.0001 for i in range(360)])
    velas.loc[entrada, ["abertura", "maxima", "minima", "fechamento", "recebido_em"]] = [9.0, 9.0, 9.0, 9.0, entrada + pd.Timedelta(minutes=1)]

    leitura = avaliar_regime_m15(velas, entrada)

    assert leitura["direcao"] == 1
    assert leitura["motivo"] == ""


def test_duas_carteiras_registram_sinal_e_limite_de_exposicao(tmp_path):
    class H1:
        def ler(self, ativo, como_de=None):
            final = 1.2 if ativo == "USDJPY" else 0.8
            return candles_h1([1.0] * 50 + [final])

    diario = Diario(tmp_path / "diario.db")
    sombra = CarteirasSombraForex(diario, H1(), limite_exposicao_usd=1)

    def sinal(chave, ativo):
        return {"chave": chave, "ativo": ativo, "candle": 5, "expiracao_min": 5, "payout": 0.85,
                "entrada_em": "2026-12-03T04:00:00+00:00", "expira_em": "2026-12-03T04:05:00+00:00"}

    sombra.registrar(sinal=sinal("a", "USDJPY"), direcao=1, indicadores={"rsi": 51.2})
    sombra.registrar(sinal=sinal("b", "GBPUSD"), direcao=-1, indicadores={"rsi": 48.8})
    linhas = diario.con.execute("SELECT chave, carteira, filtro, motivo_bloqueio, exposicao_usd FROM sinais_forex_sombra ORDER BY chave, carteira").fetchall()

    assert len(linhas) == 6
    assert next(r for r in linhas if r["chave"] == "a" and r["carteira"] == "sombra_filtro")["filtro"] == "executada"
    bloqueada = next(r for r in linhas if r["chave"] == "b" and r["carteira"] == "sombra_filtro")
    assert bloqueada["filtro"] == "bloqueada"
    assert "exposição" in bloqueada["motivo_bloqueio"]
    assert bloqueada["exposicao_usd"] == 1
    desafiante = next(r for r in linhas if r["chave"] == "a" and r["carteira"] == "sombra_regime_consenso")
    assert desafiante["filtro"] == "bloqueada"
    assert "M1 indisponíveis" in desafiante["motivo_bloqueio"]


def test_carteira_desafiante_exige_regime_e_consenso_usd(tmp_path):
    class H1:
        def ler(self, ativo, como_de=None):
            return candles_h1([1.0 + i * 0.001 for i in range(55)])

    class M1:
        def __init__(self):
            inicio = "2026-12-03T00:00:00Z"
            self.pares = {
                "EURUSD": candles_m1(inicio, list(reversed([1.0 + i * 0.0001 for i in range(360)]))),
                "GBPUSD": candles_m1(inicio, list(reversed([1.2 + i * 0.0001 for i in range(360)]))),
                "USDJPY": candles_m1(inicio, [150.0 + i * 0.01 for i in range(360)]),
            }

        def ler(self, ativo, **_):
            return self.pares[ativo]

    diario = Diario(tmp_path / "diario.db")
    sombra = CarteirasSombraForex(diario, H1(), velas_m1=M1())
    sinal = {"chave": "regime", "ativo": "USDJPY", "candle": 5, "expiracao_min": 5, "payout": 0.85,
             "entrada_em": "2026-12-03T06:00:00+00:00", "expira_em": "2026-12-03T06:05:00+00:00"}

    sombra.registrar(sinal=sinal, direcao=1, indicadores={})

    desafiante = diario.con.execute("SELECT filtro, motivo_bloqueio FROM sinais_forex_sombra WHERE chave = ? AND carteira = ?",
                                    ("regime", "sombra_regime_consenso")).fetchone()
    assert desafiante["filtro"] == "executada"
    assert desafiante["motivo_bloqueio"] == ""


def test_carteira_desafiante_bloqueia_calendario_de_alto_impacto(tmp_path):
    class H1:
        def ler(self, ativo, como_de=None):
            return candles_h1([1.0 + i * 0.001 for i in range(55)])

    class M1:
        def __init__(self):
            inicio = "2026-12-03T00:00:00Z"
            self.pares = {
                "EURUSD": candles_m1(inicio, list(reversed([1.0 + i * 0.0001 for i in range(360)]))),
                "GBPUSD": candles_m1(inicio, list(reversed([1.2 + i * 0.0001 for i in range(360)]))),
                "USDJPY": candles_m1(inicio, [150.0 + i * 0.01 for i in range(360)]),
            }

        def ler(self, ativo, **_):
            return self.pares[ativo]

    diario = Diario(tmp_path / "diario.db")
    sombra = CarteirasSombraForex(diario, H1(), velas_m1=M1())
    sinal = {"chave": "agenda", "ativo": "USDJPY", "candle": 5, "expiracao_min": 5, "payout": 0.85,
             "entrada_em": "2026-12-03T06:00:00+00:00", "expira_em": "2026-12-03T06:05:00+00:00"}

    sombra.registrar(sinal=sinal, direcao=1, indicadores={}, vetos_calendario=("calendário: Payroll em 06:00 UTC",))

    desafiante = diario.con.execute("SELECT filtro, motivo_bloqueio FROM sinais_forex_sombra WHERE chave = ? AND carteira = ?",
                                    ("agenda", "sombra_regime_consenso")).fetchone()
    assert desafiante["filtro"] == "bloqueada"
    assert "Payroll" in desafiante["motivo_bloqueio"]


def test_exportar_csv_cria_cabecalho_sem_operacoes(tmp_path):
    diario = Diario(tmp_path / "diario.db")
    sombra = CarteirasSombraForex(diario, object())

    caminho = sombra.exportar_csv(tmp_path / "forex.csv")

    with caminho.open(encoding="utf-8", newline="") as f:
        cabecalho = next(csv.reader(f, delimiter=";"))
    assert cabecalho[:13] == ["Entrada BRT", "Fechamento BRT", "Paridade", "Timeframe", "Modalidade", "Carteira",
                              "Direção", "Resultado", "P&L simulado", "Preço entrada", "Preço saída", "Motivo saída",
                              "Expiração/limite (min)"]
    assert cabecalho[-2:] == ["Filtro", "Motivo do bloqueio"]


def test_relatorio_lê_csv_brasileiro_e_ignora_bloqueadas_no_placar(tmp_path):
    caminho = tmp_path / "historico.csv"
    cabecalho = ["Entrada BRT", "Fechamento BRT", "Paridade", "Timeframe", "Modalidade", "Carteira",
                 "Direção", "Resultado", "P&L simulado", "Preço entrada", "Preço saída", "Motivo saída",
                 "Expiração/limite (min)", "Direção USD", "Tendência H1", "Preço vs EMA H1 (%)", "Inclinação EMA H1",
                 "Indicadores entrada", "Exposição USD aberta na entrada", "Inverteu direção no mesmo par em menos de 60 min",
                 "Filtro", "Motivo do bloqueio"]
    rows = [
        ["2026-12-01 09:00:00", "2026-12-01 09:05:00", "EURUSD", "M5", "expiracao_fixa", "sombra_atual", "Venda", "ganho", "0,85", "1,1", "1,0", "expiracao", "5", "USD alta", "baixa", "-0,1", "-0,01", "{}", "0", "não", "executada", ""],
        ["2026-12-01 09:01:00", "2026-12-01 09:06:00", "GBPUSD", "M5", "expiracao_fixa", "sombra_filtro", "Compra", "perda", "-1", "1,2", "1,1", "expiracao", "5", "USD baixa", "alta", "0,1", "0,01", "{}", "0", "não", "bloqueada", "fora da tendência"],
        ["2026-12-01 09:02:00", "2026-12-01 09:07:00", "USDJPY", "M5", "expiracao_fixa", "sombra_filtro", "Compra", "ganho", "0,85", "150", "151", "expiracao", "5", "USD alta", "alta", "0,1", "0,01", json.dumps({"a": 1}), "0", "não", "executada", ""],
        ["2026-12-01 09:03:00", "2026-12-01 09:08:00", "USDJPY", "M5", "expiracao_fixa", "sombra_regime_consenso", "Compra", "ganho", "0,85", "150", "151", "expiracao", "5", "USD alta", "alta", "0,1", "0,01", "{}", "0", "não", "executada", ""],
    ]
    with caminho.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(cabecalho)
        w.writerows(rows)

    r = relatorio_csv(caminho)

    filtrada = r["carteiras"]["sombra_filtro"]
    assert filtrada["operacoes"] == 1
    assert filtrada["ganhos"] == 1
    assert filtrada["bloqueadas"] == 1
    assert filtrada["pnl_total"] == pytest.approx(0.85)
    assert r["carteiras"]["sombra_atual"]["operacoes"] == 1
    assert r["carteiras"]["sombra_atual"]["ganhos"] == 1
    assert r["carteiras"]["sombra_regime_consenso"]["operacoes"] == 1
    assert r["carteiras"]["sombra_regime_consenso"]["ganhos"] == 1
    assert r["aviso_nao_conclusivo"] is True
