"""P3 (estudos/e9/rodar_p3.py): contas do carry, sem olhar o futuro, margem, liquidação e proteção de período. Só dados sintéticos."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

CAMINHO = Path(__file__).resolve().parents[1] / "estudos" / "e9" / "rodar_p3.py"
_spec = importlib.util.spec_from_file_location("rodar_p3", CAMINHO)
p3 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(p3)


def _dados(preco, premio: float = 0.0) -> pd.DataFrame:
    idx = pd.date_range("2025-01-01", periods=len(preco), freq="1h", tz="UTC")
    s = np.asarray(preco, float)
    f = s * (1 + premio)
    return pd.DataFrame({"s_ab": s, "s_fe": s, "f_ab": f, "f_fe": f, "m_ab": f, "m_max": f}, index=idx)


def _funding(d: pd.DataFrame, taxa: float) -> pd.Series:
    return pd.Series(taxa, index=d.index[d.index.hour % 8 == 0])


def test_preco_parado_sem_custo_rende_so_o_funding():
    d = _dados([100.0] * 49)
    r = p3.simular(d, _funding(d, 0.001), 1, 0.0, 0.0, 0.0)
    # entra na abertura da hora 0 (o funding das 00:00 da entrada não conta); recebe 6 liquidações de 0,1% sobre metade do capital
    assert r["funding_liquidacoes"] == 6
    assert r["total"] == pytest.approx(6 * 0.001 * 0.5)
    assert r["base"] == pytest.approx(0.0, abs=1e-12)


def test_custo_de_ida_e_volta_e_a_soma_das_quatro_ordens():
    d = _dados([100.0] * 10)
    r = p3.simular(d, _funding(d, 0.0), 1, 0.001, 0.0005, 0.0001)
    nocional = 0.5 / 1.001  # o spot é comprado com metade do capital, taxa incluída
    assert r["total"] == pytest.approx(-nocional * (2 * 0.001 + 2 * 0.0005 + 4 * 0.0001), rel=1e-3)
    assert r["total"] == pytest.approx(r["funding"] + r["base"] - r["custos"])


def test_posicao_e_neutra_quando_o_preco_se_move():
    d = _dados(np.linspace(100, 125, 200))
    r = p3.simular(d, _funding(d, 0.0), 1, 0.0, 0.0, 0.0)
    assert r["total"] == pytest.approx(0.0, abs=1e-12)


def test_base_que_fecha_rende_para_quem_vendeu_o_premio():
    d = _dados([100.0] * 10)
    d.loc[d.index[0], "f_ab"] = 101.0  # vende o futuro 1% acima e recompra no preço do spot
    r = p3.simular(d, _funding(d, 0.0), 1, 0.0, 0.0, 0.0)
    assert r["total"] == pytest.approx(0.5 * 0.01)


def test_funding_negativo_e_pago():
    d = _dados([100.0] * 25)
    r = p3.simular(d, _funding(d, -0.001), 1, 0.0, 0.0, 0.0)
    assert r["total"] < 0 and r["fracao_funding_negativo"] == 1.0


def test_alta_forte_rebalanceia_e_nao_liquida():
    d = _dados(np.linspace(100, 250, 2000))
    r = p3.simular(d, _funding(d, 0.0), 2, 0.001, 0.0005, 0.0001)
    assert not r["liquidado"] and r["rebalanceamentos"] >= 1
    assert r["total"] == pytest.approx(r["funding"] + r["base"] - r["custos"])


def test_salto_dentro_da_hora_liquida():
    d = _dados([100.0] * 10)
    d.loc[d.index[5], "m_max"] = 200.0
    assert p3.simular(d, _funding(d, 0.0), 2, 0.0, 0.0, 0.0)["liquidado"]


def test_v2_so_entra_depois_da_media_e_na_hora_seguinte():
    d = _dados([100.0] * (24 * 20))
    f = _funding(d, 0.001)
    alvo = p3.sinal_v2(f)
    primeira = alvo[alvo].index[0]
    assert primeira == f.index[p3.MEDIA_V2 - 1]
    r = p3.simular(d, f, 1, 0.0, 0.0, 0.0, alvo)
    esperado = (f.index > primeira + pd.Timedelta(hours=1)).sum()  # a liquidação que decidiu não é recebida
    assert r["funding_liquidacoes"] == esperado


def test_arquivos_de_fevereiro_de_2026_em_diante_nao_sao_abertos(tmp_path):
    (tmp_path / "BTCUSDT-1h-2026-01.csv").write_text("1767225600000,1,2,0.5,1.5,0,0,0,0,0,0,0\n", encoding="utf-8")
    for nome in ("BTCUSDT-1h-2026-02.csv", "BTCUSDT-1h-2026-08.csv", "sem-data.csv"):
        (tmp_path / nome).write_text("quebra a leitura\x00", encoding="utf-8")
    assert [a.name for a in p3._csvs(tmp_path)] == ["BTCUSDT-1h-2026-01.csv"]
    assert len(p3.ler_klines(tmp_path)) == 1


def test_tempo_em_milissegundos_e_microssegundos():
    t = p3._tempo(pd.Series(["1767225600000", "1767225600000000"]))
    assert t[0] == t[1] == pd.Timestamp("2026-01-01", tz="UTC")


def test_criterio():
    assert p3.passa(0.08, 0.05, [1, 1, 1, -1])
    assert not p3.passa(0.08, 0.03, [1, 1, 1, 1])
    assert not p3.passa(0.08, 0.05, [1, 1, -1, -1])
