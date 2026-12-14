"""P4 (estudos/e9/rodar_p4.py): execução, stops, funding, ausência de olhar o futuro e veredito. Só dados sintéticos."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

PASTA = Path(__file__).resolve().parents[1] / "estudos" / "e9"
sys.path.insert(0, str(PASTA))
_spec = importlib.util.spec_from_file_location("rodar_p4", PASTA / "rodar_p4.py")
p4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(p4)

INI = pd.Timestamp("2022-01-01", tz="UTC")


def _horas(fech, maxima=None, minima=None, abertura=None) -> pd.DataFrame:
    idx = pd.date_range(INI, periods=len(fech), freq="1h")
    c = np.asarray(fech, float)
    o = np.asarray(abertura, float) if abertura is not None else np.r_[c[0], c[:-1]]
    return pd.DataFrame({"abertura": o, "maxima": maxima if maxima is not None else np.maximum(o, c),
                         "minima": minima if minima is not None else np.minimum(o, c), "fechamento": c, "volume": 1.0}, index=idx)


def _precos(h, taxa_funding: float = 0.0) -> "p4.Precos":
    f = pd.Series(taxa_funding, index=h.index[h.index.hour % 8 == 0])
    return p4.Precos(h, f, inicio=h.index[0])


def _vazio(n: int) -> dict:
    s = {c: np.zeros(n, bool) for c in ("entra_c", "entra_v", "sai_c", "sai_v")}
    s |= {"stop_c": np.full(n, np.nan), "stop_v": np.full(n, np.nan), "movel_c": np.full(n, -np.inf), "movel_v": np.full(n, np.inf)}
    return s


def test_compra_sai_por_sinal_com_custos():
    h = _horas([100, 100, 110, 120, 120, 120], abertura=[100, 100, 100, 110, 120, 120])
    s = _vazio(6)
    s["entra_c"][1], s["stop_c"][1], s["sai_c"][4] = True, 50.0, True
    pnl, ops = p4.operar(_precos(h), s, slip=1e-4)
    peso = p4.RISCO / 0.5
    esperado = peso * (0.20 - (p4.TAXA + 1e-4) - (p4.TAXA + 1e-4) * 1.2)
    assert ops[0][:3] == (1, 4, 1)
    assert ops[0][3] == pytest.approx(esperado)
    assert pnl.sum() == pytest.approx(esperado)


def test_venda_ganha_na_queda():
    h = _horas([100, 100, 90, 80, 80], abertura=[100, 100, 100, 90, 80])
    s = _vazio(5)
    s["entra_v"][1], s["stop_v"][1], s["sai_v"][4] = True, 200.0, True
    _, ops = p4.operar(_precos(h), s, slip=0.0, taxa=0.0)
    assert ops[0][3] == pytest.approx(p4.RISCO / 1.0 * 0.20)


def test_stop_perde_o_risco_e_salto_sai_na_abertura():
    h = _horas([100, 100, 100, 100], minima=[100, 100, 94, 100])
    s = _vazio(4)
    s["entra_c"][1], s["stop_c"][1] = True, 95.0
    _, ops = p4.operar(_precos(h), s, slip=0.0, taxa=0.0)
    assert ops[0][3] == pytest.approx(-p4.RISCO - p4.RISCO / 0.05 * p4.STOP_EXTRA * 0.95)
    h2 = _horas([100, 100, 80, 80], abertura=[100, 100, 80, 80])
    _, ops2 = p4.operar(_precos(h2), s, slip=0.0, taxa=0.0)
    assert ops2[0][3] == pytest.approx(p4.RISCO / 0.05 * (-0.20 - p4.STOP_EXTRA * 0.8))


def test_exposicao_nunca_passa_de_1x():
    h = _horas([100, 100, 101, 101])
    s = _vazio(4)
    s["entra_c"][1], s["stop_c"][1] = True, 99.99
    s["sai_c"][3] = True
    _, ops = p4.operar(_precos(h), s, slip=0.0, taxa=0.0)
    assert ops[0][3] == pytest.approx(0.01)  # peso 1: ganha 1%, não 100%


def test_stop_movel_so_anda_a_favor():
    h = _horas([100, 100, 120, 130, 121, 121], minima=[100, 100, 119, 129, 114, 121], abertura=[100, 100, 120, 130, 121, 121])
    s = _vazio(6)
    s["entra_c"][1], s["stop_c"][1] = True, 90.0
    s["movel_c"][2], s["movel_c"][3] = 115.0, 80.0  # o 80 não pode afrouxar o stop
    _, ops = p4.operar(_precos(h), s, slip=0.0, taxa=0.0)
    assert ops[0][1] == 4
    assert ops[0][3] == pytest.approx(p4.RISCO / 0.10 * (0.15 - p4.STOP_EXTRA * 1.15))


def test_funding_cobra_o_comprado_e_paga_o_vendido():
    h = _horas([100.0] * 20)
    for lado, chave_e, chave_stop, chave_sai, stop in ((1, "entra_c", "stop_c", "sai_c", 50.0), (-1, "entra_v", "stop_v", "sai_v", 200.0)):
        s = _vazio(20)
        s[chave_e][1], s[chave_stop][1], s[chave_sai][18] = True, stop, True
        _, ops = p4.operar(_precos(h, 0.001), s, slip=0.0, taxa=0.0)
        peso = min(1.0, p4.RISCO / (abs(100 - stop) / 100))
        assert ops[0][3] == pytest.approx(-lado * peso * 2 * 0.001)  # liquidações das horas 8 e 16


def test_velas_so_completas_e_sinal_so_depois_de_fechar():
    h = _horas(np.arange(100, 100 + 24 * 3 + 5, dtype=float))
    v = p4.velas(h, 24)
    assert len(v) == 3
    s = p4.sinais(v, "F2_rompimento", 2)
    g = p4.na_grade(s.assign(entra_c=True), h.index, 24)
    assert list(np.flatnonzero(g["entra_c"])) == [24, 48, 72]


def _passeio(dias: int, semente: int = 5) -> pd.DataFrame:
    rng = np.random.default_rng(semente)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.006, dias * 24)))
    o = np.r_[c[0], c[:-1]]
    h = _horas(c, np.maximum(o, c) * 1.001, np.minimum(o, c) * 0.999, o)
    h["volume"] = np.exp(rng.normal(0, 1, len(h)))
    return h


@pytest.mark.parametrize("familia", list(p4.FAMILIAS))
def test_nenhum_sinal_olha_o_futuro(familia):
    h = _passeio(260)
    corte = 24 * 200
    for horas, tf in ((4, "4h"), (24, "1d")):
        par = p4.FAMILIAS[familia][tf][0]
        cheio = p4.sinais(p4.velas(h, horas), familia, par)
        curto = p4.sinais(p4.velas(h.iloc[:corte], horas), familia, par)
        pd.testing.assert_frame_equal(cheio.loc[curto.index], curto)


@pytest.mark.parametrize("familia", list(p4.FAMILIAS))
def test_cada_familia_opera_e_as_contas_fecham(familia):
    h = _passeio(500)
    p = _precos(h)
    s = p4.na_grade(p4.sinais(p4.velas(h, 4), familia, p4.FAMILIAS[familia]["4h"][0]), p.idx, 4)
    pnl, ops = p4.operar(p, s, slip=1e-4)
    assert ops
    assert pnl.sum() == pytest.approx(sum(o[3] for o in ops))
    assert all(a[1] <= b[0] for a, b in zip(ops, ops[1:]))  # sem posições sobrepostas
    assert {o[2] for o in ops} == {1, -1}


def test_avaliar_de_ponta_a_ponta_em_passeio_aleatorio_nao_aprova(monkeypatch):
    horas = {a: _passeio(700, i) for i, a in enumerate(p4.ATIVOS)}
    monkeypatch.setattr(p4, "AVAL_INI", INI + pd.Timedelta(days=200))
    monkeypatch.setattr(p4, "OOS_INI", INI + pd.Timedelta(days=550))
    precos = {a: p4.Precos(h, pd.Series(0.0, index=h.index[::8]), inicio=p4.AVAL_INI) for a, h in horas.items()}
    m = p4.avaliar(precos, horas, "F2_rompimento", "1d", np.random.default_rng(0), placebos=20)
    assert m["veredito"] != "candidata"
    assert 0 <= m["percentil_placebo"] <= 100
    assert m["custo_2x_total"] < m["tudo"]["total"]


def test_veredito():
    bom = {"oos_total": 1, "ativos_positivos": 3, "periodos_positivos": 4, "parametros_positivos": 3, "custo_2x_total": 1, "atraso_total": 1,
           "ic_dev": [0.01, 0.2], "percentil_placebo": 99, "operacoes": 300, "sharpe": 1.6}
    assert p4.veredito(bom) == "candidata"
    assert p4.veredito(bom | {"ic_dev": [-0.01, 0.2], "sharpe": 0.9}) == "inconclusiva_promissora"
    assert p4.veredito(bom | {"ic_dev": [-0.01, 0.2], "sharpe": 0.4}) == "sem_vantagem_medida"
    assert p4.veredito(bom | {"oos_total": -1}) == "sem_vantagem_medida"
