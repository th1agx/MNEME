"""P9: fluxo de ordens negócio a negócio. Só dados sintéticos, sem rede."""

import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estudos" / "e9"))

import baixar_p9  # noqa: E402
import rodar_p9 as p9  # noqa: E402

DIA = 86_400_000


def _negocios(dias=9, por_dia=20_000, semente=0, inicio="2025-03-01"):
    rng = np.random.default_rng(semente)
    n = dias * por_dia
    t0 = int(pd.Timestamp(inicio, tz="UTC").timestamp() * 1000)
    t = np.sort(rng.integers(0, dias * DIA, n)) + t0
    preco = 2000 * np.exp(np.cumsum(rng.normal(0, 2e-5, n)))
    return p9.Negocios(t, preco, rng.lognormal(0, 1, n), rng.random(n) < 0.5)


def test_download_so_meses_da_exploracao():
    assert baixar_p9.MESES[0] == "2024-12" and baixar_p9.MESES[-1] == "2026-01" and len(baixar_p9.MESES) == 14


def test_leitura_aceita_com_e_sem_cabecalho_e_converte_microssegundos(tmp_path):
    def grava(nome, texto):
        with zipfile.ZipFile(tmp_path / nome, "w") as z:
            z.writestr("x.csv", texto)
        return p9.ler_zip(tmp_path / nome)
    f = grava("f.zip", "agg_trade_id,price,quantity,first_trade_id,last_trade_id,transact_time,is_buyer_maker\n1,10.5,2,1,1,1735689600123,true\n")
    s = grava("s.zip", "1,10.5,2,1,1,1735689600123456,False,True\n2,11,1,2,2,1735689601123456,True,True\n")
    assert f.t.tolist() == [1735689600123] and f.compra.tolist() == [False]  # comprador parado no livro: quem agrediu vendeu
    assert s.t.tolist() == [1735689600123, 1735689601123] and s.compra.tolist() == [True, False]


def test_limiar_de_negocio_grande_usa_so_os_7_dias_anteriores():
    a = p9.Agregador()
    n = _negocios()
    a.agregar(n)
    lim = pd.Series(a.limiares).sort_index()
    assert np.isnan(lim.iloc[:7]).all()
    ini = int(n.t[0] // DIA)
    antes = (n.preco * n.qtd)[(n.t // DIA >= ini) & (n.t // DIA < ini + 7)]
    assert lim.iloc[7] == pytest.approx(np.quantile(antes, 0.99), rel=0.02)


def test_minuto_soma_saldo_de_quem_agride_e_so_negocios_antes_do_fim():
    t0 = int(pd.Timestamp("2025-03-01", tz="UTC").timestamp() * 1000)
    n = p9.Negocios(np.array([t0, t0 + 59_999, t0 + 60_000]), np.array([10.0, 11.0, 12.0]), np.array([1.0, 2.0, 5.0]), np.array([True, False, True]))
    m = p9.Agregador().agregar(n)["minuto"]
    fim = pd.Timestamp("2025-03-01 00:01", tz="UTC")  # índice é o fim do minuto
    assert m.loc[fim, ["vol", "saldo", "fecha", "maxima", "minima"]].tolist() == [32.0, -12.0, 11.0, 11.0, 10.0]
    assert m.loc[fim + pd.Timedelta(minutes=1), "vol"] == 60.0


def test_precos_da_grade_sao_o_primeiro_negocio_a_partir_da_hora():
    t0 = int(pd.Timestamp("2025-03-01 00:05", tz="UTC").timestamp() * 1000)
    n = p9.Negocios(t0 + np.array([-1, 0, 1999, 2000, 60_000, 62_500]), np.array([1.0, 2, 3, 4, 5, 6]), np.ones(6), np.ones(6, bool))
    g = p9.Agregador().agregar(n)["grade"].loc[pd.Timestamp("2025-03-01 00:05", tz="UTC")]
    assert g[["p0", "p2", "p60", "p62"]].tolist() == [2.0, 4.0, 5.0, 6.0]


def test_concentracao_e_a_parte_dos_10_segundos_mais_ativos():
    t0 = int(pd.Timestamp("2025-03-01", tz="UTC").timestamp() * 1000)
    s = np.arange(300)
    qtd = np.where(s >= 290, 29.0, 1.0)  # 290 s de volume 1 e 10 s de volume 29: metade do volume em 10 s
    n = p9.Negocios(t0 + s * 1000, np.ones(300), qtd, np.ones(300, bool))
    g = p9.Agregador().agregar(n)["grade"]
    assert g.loc[pd.Timestamp("2025-03-01 00:05", tz="UTC"), "conc5"] == pytest.approx(0.5)


def _atributos(n, spot):
    f, s = p9.Agregador().agregar(n), p9.Agregador().agregar(spot)
    return p9.atributos(f["minuto"], s["minuto"], f["grade"])


def test_cortar_o_futuro_nao_muda_nenhum_atributo_anterior():
    n, s = _negocios(12, 8000, 1), _negocios(12, 8000, 2)
    corte = int(n.t[0] // DIA + 10) * DIA + 3_600_000 * 7
    ate = lambda x: p9.Negocios(*(c[x.t < corte] for c in (x.t, x.preco, x.qtd, x.compra)))  # noqa: E731
    inteiro, cortado = _atributos(n, s), _atributos(ate(n), ate(s))
    fim = pd.Timestamp(corte, unit="ms", tz="UTC")
    a, b = inteiro[inteiro.index <= fim], cortado[cortado.index <= fim]
    assert len(b) > 2900 and set(p9.COLUNAS["F"]) == set(a.columns)
    assert b.iloc[-1].notna().all()
    pd.testing.assert_frame_equal(a, b, check_freq=False)


def test_absorcao_acusa_preco_que_nao_responde_ao_fluxo():
    rng = np.random.default_rng(3)
    idx = pd.date_range("2025-03-01", periods=3000, freq="5min", tz="UTC")
    saldo = pd.Series(rng.normal(0, 100, 3000), idx)
    r = 0.01 * saldo + rng.normal(0, 0.1, 3000)
    r.iloc[-1], saldo.iloc[-1] = 0.0, 300.0  # muita compra e preço parado
    assert p9.absorcao(r, saldo).iloc[-1] < -10


def test_treino_termina_60_min_antes_do_mes_de_teste():
    idx = pd.date_range("2025-01-01", "2025-06-30 23:55", freq="5min", tz="UTC")
    for tr, te in p9.dobras(idx, 60):
        assert idx[tr].max() + pd.Timedelta(minutes=120) <= idx[te].min()
        assert len(set(idx[te].month)) == 1
    assert len(p9.dobras(idx, 60)) == 2  # 4 meses de treino, depois maio e junho


def test_operacoes_nao_se_sobrepoem_e_pagam_custo_e_funding():
    idx = pd.date_range("2025-05-01", periods=6, freq="5min", tz="UTC")
    q = pd.DataFrame({"prev": [9.0, 9, 1, -9, 9, 9], "limite": 5.0, "ret": [20.0, 99, 99, 10, 99, 99]}, idx)
    f = pd.Series([0.001], [pd.Timestamp("2025-05-01 00:10", tz="UTC")])
    o = p9.operar(q, 15, 12.0, f)
    assert o.index.tolist() == [idx[0], idx[3]]
    assert o["bruto"].tolist() == [20.0, -10.0]
    assert o["liquido"].tolist() == pytest.approx([20 - 12 - 10, -10 - 12])  # comprado paga 10 bps de funding


def test_sorteio_por_dia_acha_lucro_claro_e_nao_acha_ruido():
    rng = np.random.default_rng(4)
    idx = pd.date_range("2025-05-01", periods=3000, freq="1h", tz="UTC")
    dias = pd.date_range("2025-05-01", periods=125, freq="D", tz="UTC")
    bom = pd.DataFrame({"liquido": rng.normal(20, 50, 3000)}, idx)
    nulo = pd.DataFrame({"liquido": rng.normal(0, 50, 3000)}, idx)
    assert p9.limite_inferior(bom, dias, 0.05 / 82, rng) > 10
    assert p9.limite_inferior(nulo, dias, 0.05 / 82, rng) < 0
    assert p9.limite_diferenca(bom, nulo, dias, rng) > 10


def test_veredito_exige_todos_os_criterios():
    ok = {k: True for k in p9.CRITERIOS}
    assert p9.veredito(ok) == "vai_para_confirmacao"
    assert p9.veredito(ok | {"placebo": False}) == "sem_vantagem_medida"


def test_corrige_so_o_trecho_com_quantidade_em_escala_errada():
    ini = int(pd.Timestamp("2025-07-16 16:41", tz="UTC").timestamp() * 1000)
    qtd = np.r_[np.full(100, 1.25), [3.0, 4.0], np.full(20, 1.25), np.full(80, 125.0), np.full(100, 1.25)]
    n = p9.Negocios(ini + np.arange(len(qtd)) * 100, np.ones(len(qtd)), qtd, np.ones(len(qtd), bool))
    c = p9.corrigir_escala(n, "futuro", "SOLUSDT")
    assert c.qtd[122:202].tolist() == [1.25] * 80 and c.qtd[100:102].tolist() == [3.0, 4.0]  # inteiros isolados são normais
    assert p9.corrigir_escala(n, "spot", "SOLUSDT") is n
    fora = p9.Negocios(n.t + DIA, n.preco, n.qtd, n.compra)
    assert (p9.corrigir_escala(fora, "futuro", "SOLUSDT").qtd == qtd).all()
