"""Candidatos pesquisados: todos começam registrados e só rodam em sombra."""

from datetime import datetime, timezone

import numpy as np
import pandas as pd

from mneme.laboratorio.dataset import construir
from mneme.laboratorio.registro import Registro
from mneme.setups import bollinger_rsi_regime_lateral_h1, sobreposicao_londres_nova_york


def velas(n: int = 8_000) -> pd.DataFrame:
    gerador = np.random.default_rng(91)
    fechamento = 100 * np.exp(np.cumsum(gerador.normal(0, 0.0008, n)))
    abertura = np.r_[fechamento[0], fechamento[:-1]]
    sobra = gerador.uniform(0.001, 0.08, n)
    volume = gerador.uniform(10, 50, n)
    return pd.DataFrame({
        "abertura": abertura, "maxima": np.maximum(abertura, fechamento) + sobra,
        "minima": np.minimum(abertura, fechamento) - sobra, "fechamento": fechamento,
        "volume": volume, "negocios": 10, "volume_comprador": volume * 0.5,
    }, index=pd.date_range("2026-01-01", periods=n, freq="1min", tz="UTC"))


def test_sobreposicao_londres_nova_york_respeita_horario_de_verao():
    momentos = pd.DatetimeIndex(pd.to_datetime([
        "2026-02-02 12:59Z", "2026-02-02 13:00Z", "2026-02-02 15:59Z", "2026-02-02 16:00Z",
        "2026-07-01 11:59Z", "2026-07-01 12:00Z", "2026-07-01 14:59Z", "2026-07-01 15:00Z",
    ]))
    assert sobreposicao_londres_nova_york(momentos).tolist() == [False, True, True, False, False, True, True, False]


def test_bollinger_rsi_em_regime_lateral_h1_nunca_muda_o_passado():
    v = velas()
    inteiro = bollinger_rsi_regime_lateral_h1(v)
    cortado = bollinger_rsi_regime_lateral_h1(v.iloc[:6_000])
    pd.testing.assert_series_equal(inteiro.loc[cortado.index], cortado, check_freq=False)


def test_livro_e_open_interest_entram_como_atributos_causais():
    v = velas(500)
    livro = pd.DataFrame({
        "ocorrido_em": v.index[::5], "recebido_em": v.index[::5],
        "desequilibrio_5": np.linspace(-0.4, 0.4, 100), "profundidade_5": np.linspace(20, 50, 100),
    })
    oi = pd.DataFrame({"ocorrido_em": v.index[::30], "recebido_em": v.index[::30], "open_interest": np.linspace(100, 120, 17)})
    x = construir(v, livro=livro, open_interest=oi)
    assert {"f_livro_desequilibrio_5", "f_livro_profundidade_5", "d_open_interest_delta_60"}.issubset(x.columns)
    completo = construir(v, livro=livro, open_interest=oi).iloc[300]
    parcial = construir(v.iloc[:301], livro=livro[livro["recebido_em"] <= v.index[300]], open_interest=oi[oi["recebido_em"] <= v.index[300]]).iloc[-1]
    pd.testing.assert_series_equal(completo, parcial)


def test_evento_historico_sem_recebimento_usa_o_horario_ocorrido():
    v = velas(500)
    oi = pd.DataFrame({"ocorrido_em": v.index[::30], "recebido_em": pd.NaT, "open_interest": np.linspace(100, 120, 17)})
    x = construir(v, open_interest=oi)
    assert x["d_open_interest_delta_60"].notna().any()


def test_funding_so_fica_disponivel_quando_e_recebido():
    v = velas(500)
    funding = pd.DataFrame({"ocorrido_em": [v.index[0]], "recebido_em": [v.index[120]], "funding": [0.001]})
    x = construir(v, funding=funding)
    assert pd.isna(x.loc[v.index[119], "d_funding"])
    assert x.loc[v.index[120], "d_funding"] == 0.001


def test_cinco_hipoteses_ficam_registradas_antes_da_medicao(tmp_path):
    from mneme.laboratorio.experimentos_mercado import HIPOTESES, registrar

    registro = Registro(tmp_path / "experimentos.jsonl", commit="teste")
    assert registrar(registro) == 5
    assert registrar(registro) == 0
    linhas = registro.todos("candidatos_mercado")
    assert len(linhas) == 5
    assert all(l["resultado"]["situacao"] == "registrada, aguardando medição" for l in linhas)


def test_desafiante_de_regime_e_consenso_so_mede_dados_novos():
    from mneme.laboratorio.experimentos_mercado import HIPOTESES

    desafiante = next(h for h in HIPOTESES if h.codigo == "FX-R2")
    assert desafiante.registrada_em == datetime(2026, 12, 9, 2, 15, tzinfo=timezone.utc)
    assert "consenso" in desafiante.enunciado.lower()
