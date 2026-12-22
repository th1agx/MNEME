"""P8: tendência em vários mercados. Só dados sintéticos, sem rede."""

import lzma
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estudos" / "e9"))

import baixar_p8  # noqa: E402
import rodar_p8 as p8  # noqa: E402


def _barras(n=1500, semente=0, deriva=0.0, inicio="2021-01-01", passo="4h"):
    rng = np.random.default_rng(semente)
    idx = pd.date_range(inicio, periods=n, freq=passo, tz="UTC")
    c = 100 * np.exp(np.cumsum(rng.normal(deriva, 0.005, n)))
    return pd.DataFrame({"abertura": np.r_[100.0, c[:-1]], "fechamento": c}, idx)


def _mercado(b, **k):
    base = dict(nome="X", grupo="cambio", barras=b, barras_ano=2190, custo=0.0, usd_na_base=False,
                carrego=pd.Series(0.0, b.index), margem=0.0, funding=pd.Series(0.0, b.index))
    return p8.Mercado(**(base | k))


def test_download_nunca_passa_de_janeiro_de_2026_e_le_so_horas_com_volume():
    assert baixar_p8.meses()[-1] == (2026, 1) and baixar_p8.meses()[0] == (2010, 1)
    assert "/2026/00/BID" in baixar_p8.url("EURUSD", 2026, 1, "BID")
    bruto = baixar_p8.REGISTRO.pack(0, 110000, 110100, 109900, 110200, 5.0) + baixar_p8.REGISTRO.pack(3600, 1, 1, 1, 1, 0.0)
    assert baixar_p8.ler_mes(lzma.compress(bruto), "EURUSD", 2020, 3) == ["2020-03-01T00:00:00+00:00,1.1,1.102,1.099,1.101"]


def test_escala_deixa_a_previsao_media_perto_de_10_em_outro_passeio_aleatorio():
    c = pd.Series(1000 + np.cumsum(np.random.default_rng(99).normal(0, 1, 200_000)) * 0.01)
    f = p8.previsoes(c, pd.Series(0.01, c.index) / c)
    for nome, s in f.items():
        assert 8.5 < s.abs().mean() < 11.5, nome
        assert s.abs().max() <= 20
    assert 8.5 < p8.combinar(f).abs().mean() < 11.5


def test_previsao_segue_a_tendencia():
    b = _barras(deriva=0.002)
    assert p8.combinar(p8.previsoes(b["fechamento"], p8.volatilidade(b["fechamento"], 210))).iloc[-1] > 5
    b = _barras(deriva=-0.002)
    assert p8.combinar(p8.previsoes(b["fechamento"], p8.volatilidade(b["fechamento"], 210))).iloc[-1] < -5


def test_cortar_o_futuro_nao_muda_as_posicoes_anteriores():
    a, b = _barras(semente=1), _barras(semente=2)
    ini = pd.Timestamp("2021-04-01", tz="UTC")
    inteiro = p8.carteira([_mercado(a, nome="A"), _mercado(b, nome="B", grupo="ouro")], ini)["posicao"]
    corte = a.index[1100]
    cortado = p8.carteira([_mercado(a[a.index <= corte], nome="A"), _mercado(b[b.index <= corte], nome="B", grupo="ouro")], ini)["posicao"]
    for m in ("A", "B"):
        assert cortado[m].abs().sum() > 0
        pd.testing.assert_series_equal(inteiro[m][inteiro[m].index <= corte], cortado[m], check_freq=False)


def test_faixa_so_negocia_fora_dela_e_vai_ate_a_borda():
    alvo = np.array([1.0, 1.05, 1.3, 1.0, 0.5])
    pos = p8.aplicar_faixa(alvo, np.full(5, 0.1))
    assert pos == pytest.approx([0.9, 0.95, 1.2, 1.1, 0.6])


def test_posicao_decidida_no_fechamento_so_rende_a_partir_da_abertura_seguinte():
    idx = pd.date_range("2021-01-01", periods=4, freq="4h", tz="UTC")
    b = pd.DataFrame({"abertura": [100.0, 110.0, 121.0, 121.0], "fechamento": [109.0, 120.0, 121.0, 133.1]}, idx)
    r = p8.render(_mercado(b, custo=0.001), np.array([1.0, 1.0, 1.0, 1.0]))
    assert r["bruto"].tolist() == pytest.approx([0.0, 0.1, 0.0, 0.1])  # a última barra é marcada no fechamento
    assert r["custo"].tolist() == pytest.approx([0.0, -0.001, 0.0, 0.0])


def test_par_com_dolar_na_base_rende_em_dolar():
    idx = pd.date_range("2021-01-01", periods=3, freq="4h", tz="UTC")
    b = pd.DataFrame({"abertura": [100.0, 100.0, 125.0], "fechamento": [100.0, 125.0, 125.0]}, idx)
    assert p8.render(_mercado(b, usd_na_base=True), np.ones(3))["bruto"].iloc[1] == pytest.approx(0.2)


def test_carrego_e_margem_seguem_o_lado_e_o_tempo_parado():
    idx = pd.DatetimeIndex(["2021-01-01 00:00", "2021-01-01 04:00", "2021-01-04 04:00"], tz="UTC")
    b = pd.DataFrame({"abertura": 1.0, "fechamento": 1.0}, idx)
    m = _mercado(b, carrego=pd.Series(0.03, idx), margem=0.01)
    tres_dias = 3 / 365
    assert p8.render(m, np.ones(3))["carrego"].iloc[1] == pytest.approx(0.02 * tres_dias)
    assert p8.render(m, -np.ones(3))["carrego"].iloc[1] == pytest.approx(-0.04 * tres_dias)


def test_funding_e_cobrado_de_quem_ja_estava_posicionado():
    idx = pd.date_range("2021-01-01", periods=4, freq="4h", tz="UTC")
    b = pd.DataFrame({"abertura": 1.0, "fechamento": 1.0}, idx)
    # liquidação às 08:00: paga quem segurou a barra de 04:00 a 08:00
    f = p8.funding_por_barra(pd.Series([0.001], [pd.Timestamp("2021-01-01 08:00", tz="UTC")]), idx)
    assert p8.render(_mercado(b, funding=f), np.ones(4))["carrego"].tolist() == pytest.approx([0, -0.001, 0, 0])


def test_multiplicador_usa_so_o_passado_e_fica_entre_1_e_2_5():
    rng = np.random.default_rng(3)
    dias = pd.date_range("2021-01-01", periods=500, freq="D", tz="UTC")
    r = pd.DataFrame(rng.normal(0, 0.01, (500, 4)), dias, list("ABCD"))
    pesos = pd.Series(0.25, r.columns)
    inteiro = p8.multiplicador(r, pesos)
    meio = p8.multiplicador(r.iloc[:300], pesos)
    pd.testing.assert_series_equal(inteiro.iloc[:300], meio, check_freq=False)
    assert inteiro.iloc[0] == 1 and 1.7 < inteiro.iloc[-1] <= 2.5
    iguais = pd.DataFrame({c: r["A"] for c in "ABCD"})
    assert p8.multiplicador(iguais, pesos).iloc[-1] == pytest.approx(1.0)


def test_pesos_por_grupo_somam_1_e_dividem_igual():
    b = _barras(300)
    ms = [_mercado(b, nome="A", grupo="cripto"), _mercado(b, nome="B", grupo="cripto"), _mercado(b, nome="C", grupo="ouro")]
    assert p8.pesos_por_grupo(ms).to_dict() == {"A": 0.25, "B": 0.25, "C": 0.5}


def test_placebo_gira_semanas_inteiras_e_mantem_os_valores():
    idx = pd.date_range("2021-08-01", periods=42 * 20, freq="4h", tz="UTC")
    f = pd.Series(np.arange(len(idx), dtype=float), idx)
    g = p8.girar(f, 6, idx[0], idx[-1] + pd.Timedelta(hours=4))
    assert sorted(g) == sorted(f) and g.iloc[42 * 6] == f.iloc[0]


def test_diferenca_de_sharpe_reconhece_a_carteira_melhor():
    rng = np.random.default_rng(5)
    ruim = rng.normal(0, 0.01, 1600)
    d = p8.diferenca_sharpe(ruim + 0.003, ruim, rng, sorteios=1000)
    assert d["diferenca"] > 3 and d["p_unilateral"] < 0.01


def test_veredito_exige_todos_os_itens():
    ok = {k: True for k in p8.ITENS}
    assert p8.veredito(ok, 0.01) == "evidencia_forte"
    assert p8.veredito(ok, -0.01) == "merece_sombra"
    assert p8.veredito(ok | {p8.ITENS[3]: False}, 0.01) == "nao_merece"
