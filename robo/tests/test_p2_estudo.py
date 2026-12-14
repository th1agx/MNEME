"""P2 (estudos/e9/rodar_p2.py): barreiras, precisão exigida, funding, ausência de vazamento no modelo de volatilidade e no regime.

Só dados sintéticos em tmp_path: nenhum teste lê `dados/binance_vision`.
"""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

PASTA = Path(__file__).resolve().parents[1] / "estudos" / "e9"
sys.path.insert(0, str(PASTA))
_spec = importlib.util.spec_from_file_location("rodar_p2", PASTA / "rodar_p2.py")
p2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(p2)


def _mercado(abertura, maxima, minima, fechamento) -> "p2.Mercado":
    n = len(abertura)
    v = pd.DataFrame({"abertura": abertura, "maxima": maxima, "minima": minima, "fechamento": fechamento, "volume": 1.0, "tb": 0.5},
                     index=pd.date_range("2025-01-01", periods=n, freq="1min", tz="UTC"))
    return p2.Mercado(v)


def test_alvo_primeiro_stop_primeiro_e_tempo():
    # Entrada na barra 1 (abertura 100). sigma = 1%: stop da compra em 99, alvo em 101 (k=1).
    m = _mercado([100] * 6, [100, 100, 101.5, 100, 100, 100], [100, 100, 99.5, 100, 100, 100], [100, 100, 100.5, 100, 100, 100])
    pos = np.array([0])
    L, S = p2.barreiras(m, pos, 3, np.array([0.01]), 1.0, 1.0)
    # barra 2 tem máxima 101,5 (alvo da compra) e mínima 99,5 (nada do stop de 99): compra bate o alvo = +100 bps; venda bate o stop do lado oposto
    assert L[0] == pytest.approx(0.01 * 1e4)
    assert S[0] == pytest.approx(-0.01 * 1e4 - p2.STOP_SLIP_BPS)


def test_stop_e_alvo_na_mesma_barra_vale_o_stop():
    m = _mercado([100] * 5, [100, 100, 102, 100, 100], [100, 100, 98, 100, 100], [100, 100, 100, 100, 100])
    L, S = p2.barreiras(m, np.array([0]), 3, np.array([0.01]), 1.0, 1.0)
    assert L[0] == pytest.approx(-0.01 * 1e4 - p2.STOP_SLIP_BPS)
    assert S[0] == pytest.approx(-0.01 * 1e4 - p2.STOP_SLIP_BPS)


def test_sem_toque_sai_por_tempo():
    m = _mercado([100, 100, 100, 100, 100], [100.1] * 5, [99.9] * 5, [100, 100, 100.2, 100.4, 100])
    L, S = p2.barreiras(m, np.array([0]), 3, np.array([0.05]), 1.0, 2.0)
    # saída no fechamento da barra aberta em t+h = barra 3 (100,4); entrada na abertura da barra 1 (100)
    assert L[0] == pytest.approx(np.log(100.4 / 100) * 1e4)
    assert S[0] == pytest.approx(-np.log(100.4 / 100) * 1e4)


def test_s0_entra_em_t_mais_1_e_sai_na_barra_t_mais_h():
    m = _mercado([10, 11, 12, 13, 14, 15], [20] * 6, [1] * 6, [10.5, 11.5, 12.5, 13.5, 14.5, 15.5])
    L, S, e, s = p2.bruto_s0(m, np.array([0]), 3)
    assert (e[0], s[0]) == (1, 3)
    assert L[0] == pytest.approx(np.log(13.5 / 11) * 1e4)
    L2, _, e2, s2 = p2.bruto_s0(m, np.array([0]), 3, atraso=1)
    assert (e2[0], s2[0]) == (2, 4) and L2[0] == pytest.approx(np.log(14.5 / 12) * 1e4)


def test_pstar_simetrico_bate_com_a_formula_simples():
    rng = np.random.default_rng(0)
    r = np.abs(rng.normal(0, 20, 200_000)) + 1e-9
    x = np.concatenate([r, -r])
    c = 10.0
    assert p2.pstar(x, c) == pytest.approx(0.5 + c / (2 * r.mean()), abs=1e-3)


def test_pstar_com_cauda_assimetrica_difere_da_media():
    x = np.concatenate([np.full(900, 5.0), np.full(100, 80.0), np.full(1000, -10.0)])
    com_media = 0.5 + 10 / (2 * np.abs(x).mean())
    assert p2.pstar(x, 10.0) != pytest.approx(com_media, abs=1e-3)


def test_funding_soma_so_dentro_da_janela_e_sinal_da_posicao():
    t = pd.to_datetime(["2025-01-01 00:00", "2025-01-01 08:00", "2025-01-01 16:00"], utc=True).as_unit("ns").asi8
    acum = np.concatenate([[0.0], np.cumsum([0.0001, 0.0002, -0.0001])])
    entra = pd.Timestamp("2025-01-01 00:00", tz="UTC").value  # a liquidação das 00:00 é na entrada: não conta (exclusive)
    sai = pd.Timestamp("2025-01-01 08:00", tz="UTC").value  # a das 08:00 é na saída: conta (inclusive)
    assert p2.funding_bps(t, acum, np.array([entra]), np.array([sai]))[0] == pytest.approx(2.0)
    assert p2.funding_bps(t, acum, np.array([entra]), np.array([entra]))[0] == pytest.approx(0.0)


def test_selecionar_sem_sobreposicao():
    sinal = np.ones(20)
    # h = 15: bloqueio de ceil(16/5) = 4 passos
    assert list(p2.selecionar(sinal, 15)) == [0, 4, 8, 12, 16]


def test_regime_so_usa_o_passado():
    rng = np.random.default_rng(1)
    idx = pd.date_range("2025-01-01", periods=30 * 288 * 2, freq="5min", tz="UTC")
    s = pd.Series(np.exp(rng.normal(0, 0.5, len(idx))), index=idx)
    r1 = p2.regimes(s)
    s2 = s.copy()
    corte = 40 * 288
    s2.iloc[corte + 1:] *= 100  # muda só o futuro
    r2 = p2.regimes(s2)
    assert (r1.iloc[: corte + 1].fillna("-") == r2.iloc[: corte + 1].fillna("-")).all()


def _serie_sintetica(dias: int, semente: int = 3) -> "p2.Mercado":
    rng = np.random.default_rng(semente)
    idx = pd.date_range("2025-01-01", periods=dias * 1440, freq="1min", tz="UTC")
    vol_dia = np.exp(np.cumsum(rng.normal(0, 0.15, dias)) * 0.3)  # volatilidade persistente de um dia para o outro
    sig = np.repeat(vol_dia, 1440) * 1e-3 * (1 + 0.5 * np.sin(np.arange(len(idx)) / 1440 * 2 * np.pi))
    c = 100 * np.exp(np.cumsum(rng.normal(0, 1, len(idx)) * sig))
    v = pd.DataFrame({"abertura": c, "maxima": c * 1.0002, "minima": c * 0.9998, "fechamento": c, "volume": 1.0, "tb": 0.5}, index=idx)
    return p2.Mercado(v)


def test_modelo_de_volatilidade_nao_olha_o_futuro():
    """Cortar os dados depois de T não muda a previsão de nenhum t anterior a T."""
    m_cheio = _serie_sintetica(110)
    corte = pd.Timestamp("2025-04-12", tz="UTC")
    m_corte = p2.Mercado(m_cheio.frame[m_cheio.frame.index < corte])
    ini_pred, fim_pred = pd.Timestamp("2025-03-01", tz="UTC"), pd.Timestamp("2025-05-01", tz="UTC")
    h = 60
    resultados = []
    for m in (m_cheio, m_corte):
        grade = pd.date_range(pd.Timestamp("2025-01-01", tz="UTC"), pd.Timestamp("2025-04-20", tz="UTC"), freq="5min")
        x, r2 = p2.atributos_vol(m, grade)
        xb, sg = p2.vol_walk_forward(x, p2.alvo_vol(r2, grade, h), grade, h, ini_pred, fim_pred)
        resultados.append(xb[grade < corte - pd.Timedelta(minutes=h)])
    a, b = resultados
    ok = a.notna() & b.notna()
    assert ok.sum() > 1000
    assert np.allclose(a[ok], b[ok], atol=1e-9)
    # a parte posterior ao último mês completo antes do corte só existe na série cheia
    assert (a.notna() & b.isna()).sum() == 0


def test_ganho_de_r2_positivo_com_volatilidade_persistente():
    m = _serie_sintetica(110)
    grade = pd.date_range(pd.Timestamp("2025-01-01", tz="UTC"), pd.Timestamp("2025-04-25", tz="UTC"), freq="5min")
    x, r2 = p2.atributos_vol(m, grade)
    h = 60
    y = p2.alvo_vol(r2, grade, h)
    xb, _ = p2.vol_walk_forward(x, y, grade, h, pd.Timestamp("2025-03-01", tz="UTC"), pd.Timestamp("2025-05-01", tz="UTC"))
    pers = p2.persistencia(r2, grade, h)
    em = grade >= pd.Timestamp("2025-03-01", tz="UTC")
    r = p2.ganho_r2(y[em], xb[em], pers[em], grade[em].floor("D").asi8, np.random.default_rng(0))
    assert r["ganho"] is not None and r["ganho"] > 0
