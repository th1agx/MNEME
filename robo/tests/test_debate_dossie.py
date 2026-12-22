"""Estudo D1: dados, dossiê e cardápio de planos. Tudo sintético."""

import sys
from pathlib import Path

import httpx
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estudos" / "tese"))
from debate import dados as dd  # noqa: E402
from debate import dossie as ds  # noqa: E402

FIM = pd.Timestamp("2025-04-10 14:30", tz="UTC")


def passeio(semente=1, dias=42, fim=FIM + pd.Timedelta(days=1), preco=50_000.0):
    rng = np.random.default_rng(semente)
    idx = pd.date_range(fim - pd.Timedelta(days=dias), fim, freq="1min", inclusive="left")
    c = preco * np.exp(np.cumsum(rng.standard_normal(len(idx)) * 6e-4))
    o = np.concatenate([[preco], c[:-1]])
    vol = rng.uniform(5, 50, len(idx))
    return pd.DataFrame({"abertura": o, "maxima": np.maximum(o, c) * 1.0003, "minima": np.minimum(o, c) * 0.9997, "fechamento": c, "volume": vol,
                         "volume_cotacao": vol * c, "volume_comprador": vol * rng.uniform(0.3, 0.7, len(idx)), "negocios": 100.0}, index=idx)


@pytest.fixture(scope="module")
def bruto():
    v = passeio()
    oi = pd.Series(np.linspace(1000, 1100, len(v.index[::5])), index=v.index[::5])
    funding = pd.Series(1e-4, index=v.index[::480])
    return v, oi, funding


def pacote(bruto, momento=FIM):
    return dd.cortar(*bruto, momento)


def test_corte_so_deixa_o_que_existia(bruto):
    d = pacote(bruto)
    assert d.velas.index[-1] == FIM - pd.Timedelta(minutes=1)
    assert d.oi.index[-1] <= FIM - pd.Timedelta(minutes=5)
    assert d.funding.index[-1] <= FIM


def test_dossie_nao_muda_quando_o_futuro_muda(bruto):
    v, oi, f = (x.copy() for x in bruto)
    v.loc[v.index >= FIM] *= 3
    oi.loc[oi.index > FIM - pd.Timedelta(minutes=5)] *= 5
    f.loc[f.index > FIM] = 0.5
    a, b = ds.montar("BTCUSDT", FIM, pacote(bruto)), ds.montar("BTCUSDT", FIM, pacote((v, oi, f)))
    assert a == b


def test_dossie_separa_contexto_e_agora_e_nao_empurra_para_a_espera(bruto):
    d = ds.montar("BTCUSDT", FIM, pacote(bruto))
    assert d.texto.index("CONTEXTO") < d.texto.index("H4:") < d.texto.index("AGORA") < d.texto.index("M5:")
    assert "condições de espera" not in d.texto
    assert set(d.evidencias) == set(d.ids) and all(i in d.texto for i in d.ids)
    assert pd.Timestamp(d.fontes["velas"]) < FIM


def test_historico_incompleto_e_recusado(bruto):
    v, oi, f = bruto
    with pytest.raises(ValueError, match="minuto"):
        ds.montar("BTCUSDT", FIM, dd.cortar(v.drop(v.index[-3000]), oi, f, FIM))


NIVEIS = [{"id": f"N{i}", "preco": p, "rotulos": []} for i, p in enumerate((98.0, 98.8, 99.2, 99.7, 100.4, 100.9, 101.6, 102.6), 1)]


def test_planos_respeitam_custo_geometria_e_limite():
    ps = ds.montar_planos(100.0, 1.0, 0.4, NIVEIS, 14e-4)
    assert ps and {p["lado"] for p in ps} == {1, -1}
    for p in ps:
        risco, ganho = p["lado"] * (p["entrada"] - p["stop"]), p["lado"] * (p["alvo"] - p["entrada"])
        custo = p["entrada"] * 14e-4
        assert 3 * custo - 1e-6 <= risco <= 2.0 + 1e-6
        assert ganho <= 3.0 + 1e-6 and (ganho - custo) / (risco + custo) >= 1.5 - 1e-6
        assert abs(p["entrada"] - 100) <= 1.5 + 1e-9
    assert all(sum(p["lado"] == lado for p in ps) <= 6 for lado in (1, -1))
    assert len({p["id"] for p in ps}) == len(ps)


def test_planos_da_venda_sao_o_espelho_da_compra():
    espelho = [{"id": "x", "preco": 200 - n["preco"], "rotulos": []} for n in NIVEIS]
    a = [p for p in ds.montar_planos(100.0, 1.0, 0.4, NIVEIS, 14e-4) if p["lado"] == 1]
    b = [p for p in ds.montar_planos(100.0, 1.0, 0.4, espelho, 14e-4) if p["lado"] == -1]
    assert [p["tipo"] for p in a] == [p["tipo"] for p in b]
    # o custo é proporcional ao preço de entrada, então só o stop é espelho exato
    assert [round(p["stop"], 4) for p in a] == [round(200 - p["stop"], 4) for p in b]


def test_sem_niveis_nao_ha_plano():
    assert ds.montar_planos(100.0, 1.0, 0.4, [], 14e-4) == []
    assert ds.montar_planos(100.0, float("nan"), 0.4, NIVEIS, 14e-4) == []


def test_direcao_dos_fatos():
    assert ds.direcao_do_numero(0.04) == "sem direção"
    assert ds.direcao_do_numero(0.2) == "alta" and ds.direcao_do_numero(-0.2) == "baixa"


def test_binance_so_faz_leitura_publica():
    vistos = []

    def responder(req):
        vistos.append((req.method, req.url.path, dict(req.headers)))
        return httpx.Response(200, json=[])

    b = dd.Binance(httpx.Client(transport=httpx.MockTransport(responder), base_url=dd.FUTUROS))
    b.pedir("/fapi/v1/klines", symbol="BTCUSDT")
    with pytest.raises(PermissionError):
        b.pedir("/fapi/v1/order", symbol="BTCUSDT")
    assert len(vistos) == 1 and vistos[0][0] == "GET"
    assert not any("apikey" in k.lower() for k in vistos[0][2])


def test_vela_em_formacao_fica_fora(monkeypatch):
    agora = pd.Timestamp("2025-04-10 14:30:20", tz="UTC")
    ms = lambda t: int(t.timestamp() * 1000)
    linhas = [[ms(t), "1", "2", "0.5", "1.5", "10", ms(t) + 59_999, "15", 3, "4", "6", "0"] for t in pd.date_range("2025-04-10 14:28", periods=3, freq="1min", tz="UTC")]
    v = dd.velas_do_rest(linhas, agora)
    assert list(v.index) == list(pd.date_range("2025-04-10 14:28", periods=2, freq="1min", tz="UTC"))
    assert v["volume_comprador"].iloc[0] == 4
