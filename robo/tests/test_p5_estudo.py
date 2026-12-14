"""Testes sintéticos do P5 (intraday). Nenhum dado real."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estudos" / "e9"))
import rodar_p5 as p5  # noqa: E402

INI = pd.Timestamp("2021-03-01", tz="UTC")  # segunda-feira


def minutos(n, preco=100.0, inicio=INI):
    idx = pd.date_range(inicio, periods=n, freq="1min")
    return pd.DataFrame({"abertura": preco, "maxima": preco, "minima": preco, "fechamento": preco, "volume": 1.0}, index=idx)


def passeio(dias, semente, inicio=INI):
    rng = np.random.default_rng(semente)
    m = minutos(dias * 1440, inicio=inicio)
    c = 100 * np.exp(np.cumsum(rng.standard_t(3, len(m)) * 6e-4))
    o = np.concatenate([[100.0], c[:-1]])
    m["abertura"], m["fechamento"] = o, c
    m["maxima"], m["minima"] = np.maximum(o, c) * 1.0002, np.minimum(o, c) * 0.9998
    m["volume"] = rng.lognormal(0, 1, len(m))
    return m


def precos(m, funding=None):
    return p5.Precos(m, pd.Series(dtype=float, index=pd.DatetimeIndex([], tz="UTC")) if funding is None else funding)


def um_sinal(quando, lado=1, stop=99.0, dist=0.5):
    return pd.DataFrame({"lado": [lado], "stop": [stop], "dist": [dist]}, index=pd.DatetimeIndex([quando]))


def test_vela_so_e_conhecida_no_fechamento():
    v = p5.velas(minutos(12), 5)
    assert list(v.index) == [INI + pd.Timedelta(minutes=5), INI + pd.Timedelta(minutes=10)]  # a terceira está incompleta


def test_entrada_um_minuto_depois_e_alvo_com_custo():
    m = minutos(60)
    m.iloc[20, m.columns.get_loc("maxima")] = 103.0
    ops = p5.operar(precos(m), um_sinal(INI + pd.Timedelta(minutes=5)), r=2.0, prazo=30, slip=1e-4)
    assert ops["entrada"].iat[0] == INI + pd.Timedelta(minutes=6)
    assert ops["motivo"].iat[0] == "alvo"
    esperado = 0.02 - 6e-4 - 6e-4 * 1.02
    assert ops["ret"].iat[0] == pytest.approx(esperado)
    assert ops["r"].iat[0] == pytest.approx(esperado / 0.01)


def test_stop_vence_o_alvo_na_mesma_vela():
    m = minutos(60)
    m.iloc[20, m.columns.get_loc("maxima")] = 103.0
    m.iloc[20, m.columns.get_loc("minima")] = 98.0
    ops = p5.operar(precos(m), um_sinal(INI + pd.Timedelta(minutes=5)), r=2.0, prazo=30, slip=1e-4)
    assert ops["motivo"].iat[0] == "stop"
    assert ops["ret"].iat[0] == pytest.approx(-0.01 - 6e-4 - (6e-4 + p5.STOP_EXTRA) * 0.99)


def test_saida_por_tempo_e_piso_do_stop():
    ops = p5.operar(precos(minutos(60)), um_sinal(INI + pd.Timedelta(minutes=5), stop=99.9, dist=0.5), r=2.0, prazo=30, slip=0.0, taxa=0.0)
    assert ops["motivo"].iat[0] == "tempo"
    assert ops["saida"].iat[0] - ops["entrada"].iat[0] == pd.Timedelta(minutes=30)
    assert ops["pnl"].iat[0] == pytest.approx(ops["ret"].iat[0])  # 1% de risco / 0,5% de stop passa do teto de 1x


def test_funding_so_se_atravessar_a_marca():
    f = pd.Series([0.001], index=pd.DatetimeIndex([INI + pd.Timedelta(minutes=10)]))
    base = dict(r=2.0, slip=0.0, taxa=0.0)
    longo = p5.operar(precos(minutos(60), f), um_sinal(INI + pd.Timedelta(minutes=5)), prazo=30, **base)
    venda = p5.operar(precos(minutos(60), f), um_sinal(INI + pd.Timedelta(minutes=5), lado=-1, stop=101.0), prazo=30, **base)
    depois = p5.operar(precos(minutos(60), f), um_sinal(INI + pd.Timedelta(minutes=15)), prazo=30, **base)
    assert longo["ret"].iat[0] == pytest.approx(-0.001)
    assert venda["ret"].iat[0] == pytest.approx(0.001)
    assert depois["ret"].iat[0] == 0.0


def test_uma_posicao_por_vez():
    s = pd.concat([um_sinal(INI + pd.Timedelta(minutes=5)), um_sinal(INI + pd.Timedelta(minutes=10))])
    assert len(p5.operar(precos(minutos(60)), s, r=2.0, prazo=30, slip=0.0)) == 1


def test_captura_de_liquidez_so_na_primeira_vela_que_passa():
    m = minutos(2 * 1440)
    m.iloc[100, m.columns.get_loc("maxima")] = 101.0  # máxima do dia 1
    for minuto in (1440 + 600, 1440 + 900):  # duas varreduras no dia 2
        m.iloc[minuto, m.columns.get_loc("maxima")] = 102.0
        m.iloc[minuto, m.columns.get_loc("volume")] = 100.0
    v = p5.velas(m, 5)
    s = p5.s2(v, pd.Series(1.0, index=v.index), 5)
    assert list(s.index) == [INI + pd.Timedelta(minutes=1440 + 605)]
    assert s["lado"].iat[0] == -1
    assert s["stop"].iat[0] == pytest.approx(102.1)


def test_btc_lidera_so_quando_o_seguidor_fica_para_tras():
    btc, eth = passeio(7, 1), passeio(7, 1)
    k = 6 * 1440 + 4  # último minuto de uma vela de 5 min
    for m, salto in ((btc, 1.05), (eth, 1.0)):
        m.iloc[k, m.columns.get_loc("fechamento")] = m["fechamento"].iat[k - 1] * salto
    vb, va = p5.velas(btc, 5), p5.velas(eth, 5)
    a = pd.Series(1.0, index=va.index)
    quando = INI + pd.Timedelta(minutes=k + 1)
    assert p5.s3(vb, va, a, 5).loc[quando, "lado"] == 1
    assert quando not in p5.s3(vb, vb, a, 5).index  # seguidor andou junto


@pytest.mark.parametrize("nome", ["s1", "s2", "s3"])
def test_sinais_nao_olham_o_futuro(nome):
    btc, eth = passeio(60, 2), passeio(60, 6)
    corte = INI + pd.Timedelta(days=56, hours=7, minutes=3)

    def gerar(b, e):
        vb, ve = p5.velas(b, 5), p5.velas(e, 5)
        a = p5.atr1h(e, ve.index)
        return p5.s3(vb, ve, a, 5) if nome == "s3" else getattr(p5, nome)(ve, a, 5)

    cheio, cortado = gerar(btc, eth), gerar(btc[btc.index < corte], eth[eth.index < corte])
    assert len(cortado) > 0
    pd.testing.assert_frame_equal(cheio[cheio.index <= corte], cortado, check_freq=False)


def test_sessoes_respeitam_horario_de_verao():
    idx = pd.DatetimeIndex(["2021-01-11 14:35", "2021-07-12 13:35", "2021-07-12 14:35", "2021-07-12 07:05",
                            "2021-07-12 00:05", "2021-07-10 13:35"], tz="UTC")
    assert list(p5.na_sessao(idx)) == ["eua", "eua", "fora", "europa", "asia", "fora"]


def test_placebo_mantem_hora_do_dia_e_lado():
    ref = pd.Series(100.0, index=pd.date_range(p5.AVAL_INI, periods=100 * 288, freq="5min"))
    s = um_sinal(p5.AVAL_INI + pd.Timedelta(days=3, hours=8), lado=-1, stop=101.0)
    out = p5.deslocar(s, ref, 40, p5.AVAL_INI, 100)
    assert out.index[0] - s.index[0] == pd.Timedelta(days=40)
    assert out["lado"].iat[0] == -1 and out["stop"].iat[0] == pytest.approx(101.0)


def test_veredito_na_ordem_do_registro():
    base = dict(operacoes_dev=300, conferencia_total=1, ativos=3, ativos_positivos=2, anos_positivos=3, custo_2x_total=1,
                atraso_2min_total=1, ic_dev=[0.01, 0.1], percentil_placebo=99, dev_total=1)
    assert p5.veredito(base) == "candidata"
    assert p5.veredito(base | {"ic_dev": [-0.01, 0.1]}) == "inconclusiva_promissora"
    assert p5.veredito(base | {"atraso_2min_total": -1}) == "sem_vantagem_medida"
    assert p5.veredito(base | {"operacoes_dev": 50}) == "amostra_insuficiente"


def test_ponta_a_ponta_em_passeio_aleatorio_nao_acha_candidata():
    inicio = p5.AVAL_INI - pd.Timedelta(days=31)
    mins = {a: passeio(75, i, inicio) for i, a in enumerate(p5.ATIVOS)}
    ps = {a: precos(m) for a, m in mins.items()}
    sinais = p5.gerar_sinais(mins, "M15")
    ref = {a: p5.velas(m, 15)["fechamento"] for a, m in mins.items()}
    rng = np.random.default_rng(0)
    for nome in p5.ESTRATEGIAS:
        m = p5.avaliar(ps, sinais[nome], nome, "M15", ref, rng, placebos=3)
        assert m["veredito"] != "candidata"
        assert m["operacoes"]["n"] >= 0
