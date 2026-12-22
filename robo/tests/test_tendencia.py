"""Tendência de 4 h ao vivo, em simulado. Só dados sintéticos, sem rede."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estudos" / "e9"))

import rodar_p4 as p4  # noqa: E402

from mneme import tendencia as t  # noqa: E402

REGISTRO = json.loads((Path(__file__).resolve().parents[1] / "estudos" / "e9" / "registro_s1_tendencia_4h.json").read_text(encoding="utf-8"))
INICIO = pd.Timestamp("2026-03-01", tz="UTC")


def _horas(n=24 * 150, semente=0, inicio="2026-01-01"):
    rng = np.random.default_rng(semente)
    idx = pd.date_range(inicio, periods=n, freq="1h", tz="UTC")
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.006, n)))
    a = np.r_[100.0, c[:-1]]
    return pd.DataFrame({"abertura": a, "maxima": np.maximum(a, c) * 1.002, "minima": np.minimum(a, c) * 0.998, "fechamento": c, "volume": 1.0}, idx)


def _funding(h):
    return pd.Series(1e-4, h.index[h.index.hour % 8 == 0])


def _rodar(h, trilha="principal", agora=None, inicio=INICIO):
    agora = agora or h.index[-1] + pd.Timedelta(hours=1)
    return t.simular({"BTCUSDT": h}, {"BTCUSDT": _funding(h)}, REGISTRO | {"inicio": str(inicio), "pares": ["BTCUSDT"]}, trilha, agora)


def test_mesmas_operacoes_e_mesmo_resultado_do_p4():
    h = _horas()
    x = p4.Precos(h, _funding(h), INICIO)
    total = 0
    r = _rodar(h)
    for L in (30, 90, 180):
        _, ops = p4.operar(x, p4.na_grade(p4.sinais(p4.velas(h, 4), "F1_momentum", L), h.index, 4), 1e-4)
        meus = r.operacoes[r.operacoes["janela"] == L]
        fechadas = [o for o in ops if o[1] < len(h) - 1]
        assert fechadas
        assert [(a, b, c) for a, b, c in zip(meus["entrada_em"], meus["saida_em"], meus["lado"])][:len(fechadas)] == [(h.index[a], h.index[b], c) for a, b, c, _ in fechadas]
        assert meus["retorno"].to_numpy()[:len(fechadas)] == pytest.approx([o[3] for o in fechadas])
        total += len(fechadas)
    assert total > 15


def test_nada_antes_do_inicio_e_comeca_zerada():
    r = _rodar(_horas())
    assert r.operacoes["entrada_em"].min() >= INICIO
    assert r.saldo.index[0] == INICIO and r.saldo.iloc[0] == pytest.approx(0, abs=0.002)


def test_vela_em_formacao_nao_gera_sinal():
    h = _horas(24 * 90)
    for corte in range(24 * 60 + 1, 24 * 60 + 9):  # hora a hora: quem já foi registrado não muda quando chegam horas novas
        parcial = _rodar(h.iloc[:corte], agora=h.index[corte - 1] + pd.Timedelta(minutes=5), inicio=pd.Timestamp("2026-02-20", tz="UTC"))
        final = _rodar(h, inicio=pd.Timestamp("2026-02-20", tz="UTC"))
        a = parcial.operacoes
        b = final.operacoes[final.operacoes["entrada_em"] <= h.index[corte - 1]]
        assert a["entrada_em"].tolist() == b["entrada_em"].tolist() and a["entrada"].tolist() == b["entrada"].tolist()


def test_entrada_aparece_na_mesma_hora_em_que_acontece():
    h = _horas(24 * 90)
    final = _rodar(h, inicio=pd.Timestamp("2026-02-20", tz="UTC"))
    e = final.operacoes["entrada_em"].iloc[4]
    ate = h[h.index <= e].copy()
    ate.iloc[-1, ate.columns.get_loc("fechamento")] = ate["abertura"].iloc[-1]
    r = _rodar(ate, agora=e + pd.Timedelta(minutes=3), inicio=pd.Timestamp("2026-02-20", tz="UTC"))
    nova = r.operacoes[r.operacoes["entrada_em"] == e]
    assert len(nova) >= 1 and nova["aberta"].all() and nova["saida_em"].isna().all()


def test_spot_nunca_vende_e_nao_paga_funding():
    h = _horas()
    r = _rodar(h, "spot")
    assert (r.operacoes["lado"] == 1).all() and len(r.operacoes) > 5


def test_diario_so_acrescenta_marca_atraso_e_acusa_divergencia(tmp_path):
    h = _horas()
    d = t.Diario(tmp_path / "d.db")
    r = _rodar(h)
    fim = h.index[-1] + pd.Timedelta(hours=1)
    n = d.gravar("principal", r, fim)
    assert n == len(r.operacoes) + int((~r.operacoes["aberta"]).sum())
    assert d.gravar("principal", r, fim + pd.Timedelta(hours=1)) == 0
    ev = d.eventos("principal")
    assert ev["atrasada"].sum() > 0 and (pd.to_datetime(ev["visto_em"]) == fim).all()
    r.operacoes.loc[r.operacoes.index[0], "entrada"] *= 1.01
    d.gravar("principal", r, fim + pd.Timedelta(hours=2))
    assert d.divergencias() == 1 and len(d.eventos("principal")) == len(ev)


def test_situacao_segue_a_regra_escrita():
    idx = pd.date_range("2026-12-22 20:00", periods=5, freq="1h", tz="UTC")
    s = lambda *v: pd.Series(v, idx[:len(v)])  # noqa: E731
    antes, depois = pd.Timestamp("2027-01-10", tz="UTC"), pd.Timestamp("2027-06-21", tz="UTC")
    assert t.situacao(s(0, 0.05, 0.01), REGISTRO, antes)["estado"] == "continua"
    assert t.situacao(s(0, 0.05, -0.051), REGISTRO, antes)["estado"] == "morreu"
    assert t.situacao(s(0, 0.05, -0.051, 0.2), REGISTRO, antes)["estado"] == "morreu"  # não ressuscita
    assert t.situacao(s(0, -0.01), REGISTRO, depois)["estado"] == "morreu"
    assert t.situacao(s(0, 0.02), REGISTRO, depois)["estado"] == "decisao_do_dono"


def test_grade_preenche_hora_sem_negocio_e_recusa_vela_velha():
    linhas = [[1767225600000 + k * 3_600_000, "10", "11", "9", "10.5", "5"] + ["0"] * 6 for k in (0, 1, 3)]
    h = t.para_grade(linhas)
    assert len(h) == 4 and h["volume"].tolist() == [5, 5, 0, 5] and h["abertura"].iloc[2] == 10.5
    with pytest.raises(RuntimeError):
        t.conferir_frescor(h, h.index[-1] + pd.Timedelta(hours=3))


# --- rodada completa e painel -----------------------------------------------------------------------------------------------------

def _tres(n=24 * 150):
    h = {p: _horas(n, k) for k, p in enumerate(REGISTRO["pares"])}
    return h, {p: _funding(x) for p, x in h.items()}


def _reg(**k):
    return REGISTRO | {"inicio": str(INICIO), "exame": "2026-12-01T00:00:00+00:00"} | k


def test_rodada_antes_do_inicio_mostra_quando_comeca(tmp_path):
    h, f = _tres(24 * 60)
    s = t.rodada(h, f, _reg(inicio="2026-03-02T20:00:00+00:00"), h["BTCUSDT"].index[-1] + pd.Timedelta(minutes=5), tmp_path)
    html = (tmp_path / "painel.html").read_text(encoding="utf-8")
    assert s["estado"] == "continua" and s["novos"] == {"principal": 0, "spot": 0}
    assert "Começa em 02/03/2026 às 17:00" in html and "1.000,00" in html


def test_rodada_mostra_operacoes_saldo_e_aviso_de_simulado(tmp_path):
    h, f = _tres()
    s = t.rodada(h, f, _reg(queda_maxima=9.0), h["BTCUSDT"].index[-1] + pd.Timedelta(minutes=5), tmp_path)
    html = (tmp_path / "painel.html").read_text(encoding="utf-8")
    assert s["novos"]["principal"] > 20 and "simulado" in html.lower() and "Bitcoin" in html and "Comprado" in html and "Vendido" in html
    assert "nan" not in html.lower() and "NaT" not in html
    saldo = 1000 * (1 + s["saldo"]["principal"])
    assert f"{saldo:,.2f}".replace(",", "x").replace(".", ",").replace("x", ".") in html


def test_quem_morre_fica_congelado_na_hora_da_morte(tmp_path):
    h, f = _tres()
    fim = h["BTCUSDT"].index[-1]
    um = t.rodada(h, f, _reg(queda_maxima=0.004), fim - pd.Timedelta(days=5), tmp_path)
    assert um["estado"] == "morreu"
    dois = t.rodada(h, f, _reg(queda_maxima=0.004), fim, tmp_path)
    assert dois["estado"] == "morreu" and dois["saldo"] == um["saldo"] and dois["novos"] == {"principal": 0, "spot": 0}
    assert "Morreu" in (tmp_path / "painel.html").read_text(encoding="utf-8")


def test_pavio_da_hora_em_formacao_nao_mata():
    h, f = _tres()
    fim = h["BTCUSDT"].index[-1]
    s = t.simular(h, f, _reg(), "principal", fim + pd.Timedelta(minutes=5)).saldo.copy()
    s.iloc[-1] = -5.0
    assert t.situacao(t.horas_fechadas(s, fim + pd.Timedelta(minutes=5)), _reg(queda_maxima=2.0), fim)["estado"] == "continua"
