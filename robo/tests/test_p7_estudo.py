"""P7: sinais CALL/PUT em M1 e M5 do estilo dos grupos. Só dados sintéticos."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estudos" / "e9"))

import rodar_p7 as p7  # noqa: E402


def _velas(cores, inicio="2021-08-02 00:00", freq="1min"):
    """Uma vela por cor: +1 sobe, -1 cai, 0 neutra."""
    t = pd.date_range(inicio, periods=len(cores), freq=freq, tz="UTC")
    ab = np.full(len(cores), 100.0)
    return pd.DataFrame({"abertura": ab, "maxima": ab + 2, "minima": ab - 2, "fechamento": ab + np.array(cores, float)}, index=t)


def test_mhi_aposta_na_minoria_das_tres_ultimas_velas_na_primeira_do_bloco_seguinte():
    v = _velas([1, 1, 1, 1, -1, 1, 1, 1, 1, 1, 1])
    s = p7.sinais_mhi(v, maioria=False)
    assert s.to_dict() == {pd.Timestamp("2021-08-02 00:05", tz="UTC"): -1, pd.Timestamp("2021-08-02 00:10", tz="UTC"): -1}
    assert p7.sinais_mhi(v, maioria=True).iloc[0] == 1


def test_mhi_sem_sinal_com_vela_neutra():
    v = _velas([1, 1, 1, 0, -1, 1])
    assert p7.sinais_mhi(v, maioria=False).empty


def test_velas_de_5_minutos_so_com_blocos_completos():
    v = _velas([1] * 12)
    v5 = p7.velas_5m(v)
    assert list(v5.index.strftime("%H:%M")) == ["00:00", "00:05"]
    assert v5["fechamento"].iloc[0] == 101.0 and v5["maxima"].iloc[0] == 102.0


def test_reversao_depois_de_tres_iguais_e_continuacao_forte():
    v5 = _velas([1, 1, 1, -1, -1], freq="5min")
    assert p7.sinais_reversao3(v5).to_dict() == {pd.Timestamp("2021-08-02 00:15", tz="UTC"): -1}
    corpos = [0.5] * 20 + [3.0]
    t = pd.date_range("2021-08-02", periods=22, freq="5min", tz="UTC")
    v = pd.DataFrame({"abertura": 100.0, "fechamento": 100.0 + np.array(corpos + [1.0]), "maxima": 100.0, "minima": 100.0}, index=t)
    v["maxima"] = v[["abertura", "fechamento"]].max(axis=1) + 0.1
    v["minima"] = v[["abertura", "fechamento"]].min(axis=1)
    assert p7.sinais_continuacao(v).to_dict() == {t[21]: 1}


def test_apuracao_tira_o_empate_e_atraso_usa_a_vela_seguinte():
    v = _velas([1, -1, 0, 1])
    s = pd.Series([1, 1, 1], index=v.index[:3])
    r = p7.apurar(v, s)
    assert r["ganhou"].tolist() == [1.0, 0.0] and len(r) == 2
    r2 = p7.apurar(v, s, atraso=1)
    assert r2["ganhou"].tolist() == [0.0, 1.0]  # vela 1 (cai), vela 2 neutra fora, vela 3 (sobe)


def test_para_no_verde_e_depois_de_tres_perdas():
    dia = pd.Timestamp("2021-08-02 12:00", tz="UTC")
    t = [dia + pd.Timedelta(minutes=i) for i in range(6)]
    r = pd.DataFrame({"ganhou": [0.0, 1.0, 1.0, 1.0, 1.0, 1.0]}, index=t)
    d = p7.gerir(r, "G1", payout=0.85)
    assert d["entradas"].iloc[0] == 3 and d["resultado"].iloc[0] == pytest.approx(-10 + 8.5 + 8.5)
    r3 = pd.DataFrame({"ganhou": [0.0, 0.0, 0.0, 1.0]}, index=t[:4])
    d3 = p7.gerir(r3, "G1", payout=0.85)
    assert d3["entradas"].iloc[0] == 3 and d3["resultado"].iloc[0] == -30


def test_meta_e_limite_e_horario_de_inicio():
    dia = pd.Timestamp("2021-08-02 11:40", tz="UTC")
    t = [dia + pd.Timedelta(minutes=20 * i) for i in range(6)]  # o primeiro, às 11:40, fica fora
    r = pd.DataFrame({"ganhou": [1.0, 1.0, 1.0, 1.0, 0.0, 0.0]}, index=t)
    d = p7.gerir(r, "G2", payout=0.85)
    assert d["entradas"].iloc[0] == 3 and d["resultado"].iloc[0] == pytest.approx(25.5)  # +20% de 100 atingido na 3ª


def test_cortar_o_futuro_nao_muda_os_sinais_do_passado():
    rng = np.random.default_rng(1)
    v = _velas(list(rng.choice([-1, 1], 3000)))
    v5 = p7.velas_5m(v)
    corte = v.index[2000]
    for f, base in ((lambda x: p7.sinais_mhi(x, False), v), (p7.sinais_reversao3, v5), (p7.sinais_continuacao, v5)):
        cheio, curto = f(base), f(base[base.index < corte])
        pd.testing.assert_series_equal(cheio[cheio.index < curto.index.max()], curto[curto.index < curto.index.max()])


def test_veredito_segue_o_registro():
    base = {"p_holm": 0.01, "oos": 0.56, "periodos_acima": 3, "percentil_placebo": 99, "atraso": 0.55, "dev": 0.56}
    assert p7.veredito(base) == "candidata"
    assert p7.veredito({**base, "p_holm": 0.2}) == "inconclusiva"
    assert p7.veredito({**base, "p_holm": 0.2, "oos": 0.53}) == "sem_vantagem_medida"
