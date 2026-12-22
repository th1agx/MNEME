"""P6: carteira de tendência e momentum. Só dados sintéticos, sem rede."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estudos" / "e9"))

import baixar_p6  # noqa: E402


def test_simbolos_so_perpetuos_em_usdt_sem_stablecoin_nem_indice():
    nomes = ["BTCUSDT", "ETHUSDT", "USDCUSDT", "BTCDOMUSDT", "DEFIUSDT", "BTCUSDT_250328", "ETHBUSD", "1000PEPEUSDT", "FDUSDUSDT", "EURUSDT"]
    assert baixar_p6.simbolos_validos(nomes) == ["1000PEPEUSDT", "BTCUSDT", "ETHUSDT"]


def test_meses_nunca_passam_de_janeiro_de_2026():
    arquivos = [f"BTCUSDT-1d-{m}.zip" for m in ("2019-09", "2025-12", "2026-01", "2026-02", "2026-08")] + ["BTCUSDT-1d-2026-01.zip.CHECKSUM"]
    assert baixar_p6.meses_permitidos(arquivos) == ["2019-09", "2025-12", "2026-01"]


import rodar_p6 as p6  # noqa: E402


def _painel(n_dias=200, moedas=("AUSDT", "BUSDT", "CUSDT"), semente=0):
    rng = np.random.default_rng(semente)
    dias = pd.date_range("2021-01-01", periods=n_dias, freq="D", tz="UTC")
    fech = pd.DataFrame(np.exp(np.cumsum(rng.normal(0, 0.03, (n_dias, len(moedas))), 0)) * 100, dias, list(moedas))
    return {"fechamento": fech, "maxima": fech * 1.01, "minima": fech * 0.99, "volume": pd.DataFrame(1.0, dias, list(moedas))}


def test_universo_usa_so_o_volume_anterior_ao_mes_e_exige_historico():
    p = _painel(130)
    p["volume"].loc[:"2021-03-31", "AUSDT"] = 10.0   # A lidera em março
    p["volume"].loc["2021-04-01":, "BUSDT"] = 50.0   # B lidera em abril, mas só conta a partir de maio
    u = p6.universo(p["volume"], p["fechamento"], tamanho=1, minimo_dias=60)
    assert not u.loc["2021-02-15"].any()             # menos de 60 dias de histórico
    assert u.loc["2021-04-20", "AUSDT"] and not u.loc["2021-04-20", "BUSDT"]
    assert u.loc["2021-05-02", "BUSDT"]


def test_donchian_entra_no_rompimento_e_sai_no_stop_movel_que_so_sobe():
    fech = pd.Series([10, 10, 10, 10, 12, 13, 14, 12.5, 11.9, 11, 11.0], dtype=float)
    estado = p6.donchian(fech.values, (fech * 1.0).values, (fech * 1.0).values, n=3)
    # dia 4: 12 > máx(10,10,10) entra; stop começa em 10 e sobe com o meio do canal: dia 7 -> (14+12)/2 = 13; 12,5 < 13 sai
    assert list(estado) == [0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0]


def test_momentum_compra_as_fortes_vende_as_fracas_e_segura_a_semana():
    dias = pd.date_range("2021-03-01", periods=21, freq="D", tz="UTC")  # 01/03/2021 é segunda
    fech = pd.DataFrame({m: 100 * (1 + k / 100) ** np.arange(21) for k, m in enumerate("ABCDEFGHIJ")}, index=dias)
    membro = pd.DataFrame(True, dias, fech.columns)
    w = p6.pesos_momentum(fech, membro, janela=3, por_lado=2)
    seg = dias[7]
    assert w.loc[seg, ["I", "J"]].tolist() == [0.25, 0.25] and w.loc[seg, ["A", "B"]].tolist() == [-0.25, -0.25]
    assert (w.loc[seg:dias[13]] == w.loc[seg]).all().all()
    assert w.loc[dias[:3]].abs().sum().sum() == 0  # sem 3 dias de histórico, sem posição


def test_resultado_desconta_taxa_slippage_e_funding_pelo_lado():
    dias = pd.date_range("2021-01-01", periods=3, freq="D", tz="UTC")
    fech = pd.DataFrame({"BTCUSDT": [100.0, 110.0, 110.0], "XUSDT": [100.0, 100.0, 90.0]}, index=dias)
    w = pd.DataFrame({"BTCUSDT": [1.0, 1.0, 0.0], "XUSDT": [0.0, -0.5, 0.0]}, index=dias)
    funding = pd.DataFrame({"BTCUSDT": [0.0, 0.001, 0.0], "XUSDT": [0.0, 0.0, 0.002]}, index=dias)
    r = p6.resultado(w, fech, funding, custo=1.0)
    # dia 2: +10% no BTC, paga 6 bps de entrada (5 + 1) e 0,1% de funding comprado
    assert r["liquido"].iloc[1] == pytest.approx(0.10 - 0.0006 - 0.001)
    # dia 3: venda de X rende +5%, recebe 0,1% de funding, paga 0,5 x 10 bps de entrada
    assert r["liquido"].iloc[2] == pytest.approx(0.05 + 0.001 - 0.5 * 0.0010)


def test_atraso_de_um_dia_desloca_os_pesos():
    dias = pd.date_range("2021-01-01", periods=4, freq="D", tz="UTC")
    w = pd.DataFrame({"BTCUSDT": [0.0, 1.0, 0.0, 0.0]}, index=dias)
    assert p6.atrasar(w, 1)["BTCUSDT"].tolist() == [0.0, 0.0, 1.0, 0.0]


def test_cortar_o_futuro_nao_muda_os_pesos_do_passado():
    p = _painel(400, moedas=tuple(f"M{i}USDT" for i in range(8)))
    cheio = p6.estrategias(p, tamanho=6, minimo_dias=60)
    corte = p["fechamento"].index[300]
    curto = p6.estrategias({k: v.loc[:corte] for k, v in p.items()}, tamanho=6, minimo_dias=60)
    for nome in ("E1b", "E2"):
        pd.testing.assert_frame_equal(cheio[nome].loc[:corte], curto[nome].loc[:corte])


def test_exposicao_bruta_nunca_passa_de_um():
    p = _painel(400, moedas=tuple(f"M{i}USDT" for i in range(8)))
    for nome, w in p6.estrategias(p, tamanho=6, minimo_dias=60).items():
        if nome not in ("por_parametro", "membro"):
            assert w.abs().sum(axis=1).max() <= 1 + 1e-9, nome


def test_veredito_segue_a_ordem_do_registro():
    base = {"ic_dev": [0.01, 0.2], "oos_total": 0.05, "periodos_positivos": 3, "percentil_placebo": 97, "parametros_ok": True,
            "custo_2x_total": 0.1, "atraso_total": 0.1, "beta_ok": True, "sharpe": 1.0}
    assert p6.veredito(base) == "candidata"
    assert p6.veredito({**base, "ic_dev": [-0.01, 0.2]}) == "inconclusiva_promissora"
    assert p6.veredito({**base, "ic_dev": [-0.01, 0.2], "sharpe": 0.6}) == "sem_vantagem_medida"
    assert p6.veredito({**base, "beta_ok": False}) == "sem_vantagem_medida"


def test_funding_cai_no_dia_em_que_a_posicao_esta_aberta(tmp_path):
    ms = lambda s: int(pd.Timestamp(s, tz="UTC").value // 10**6)  # noqa: E731
    linhas = [(ms("2021-01-02 08:00"), 0.001), (ms("2021-01-02 16:00"), 0.002), (ms("2021-01-03 00:00"), 0.004), (ms("2021-01-03 08:00"), 0.008)]
    (tmp_path / "XUSDT.csv").write_text("".join(f"{t},8,{v}\n" for t, v in linhas))
    dias = pd.date_range("2021-01-01", periods=4, freq="D", tz="UTC")
    soma, coberto = p6.ler_funding(["XUSDT", "YUSDT"], dias, tmp_path)
    # o retorno do dia 02 vai das 00:00 do dia 02 às 00:00 do dia 03: inclui a liquidação das 00:00 do dia 03
    assert soma["XUSDT"].tolist() == pytest.approx([0.0, 0.007, 0.008, 0.0])
    assert coberto["XUSDT"].all() and not coberto["YUSDT"].any()
