"""Candidatos de fluxo H1/M15: só hipótese, nunca promoção automática."""

from __future__ import annotations

import numpy as np
import pandas as pd

from mneme.setups import SETUPS, fluxo_h1_pullback_m15, rompimento_h1_reteste_m15


def velas(n: int = 12_000) -> pd.DataFrame:
    rng = np.random.default_rng(44)
    impulso = np.sin(np.arange(n) / 370) * 0.00035 + rng.normal(0.000015, 0.00022, n)
    fechamento = 1.1 * np.exp(np.cumsum(impulso))
    abertura = np.r_[fechamento[0], fechamento[:-1]]
    sombra = rng.uniform(0.00003, 0.00015, n)
    return pd.DataFrame({
        "abertura": abertura,
        "maxima": np.maximum(abertura, fechamento) + sombra,
        "minima": np.minimum(abertura, fechamento) - sombra,
        "fechamento": fechamento,
        "volume": rng.uniform(10, 30, n),
    }, index=pd.date_range("2026-01-01", periods=n, freq="1min", tz="UTC"))


def test_setups_de_fluxo_maior_so_emitem_no_fechamento_m15_e_pertencem_ao_catalogo():
    v = velas()
    regras = {
        "Fluxo H1 + pullback M15": fluxo_h1_pullback_m15,
        "Rompimento H1 + reteste M15": rompimento_h1_reteste_m15,
    }
    for nome, regra in regras.items():
        sinal = regra(v)
        assert nome in SETUPS
        assert sinal.index.equals(v.index)
        assert set(sinal.dropna().unique()) <= {-1, 0, 1}
        momentos = sinal[sinal.ne(0)].index
        assert ((momentos.minute + 1) % 15 == 0).all()


def test_setups_de_fluxo_maior_nao_usam_velas_futuras():
    v = velas()
    for regra in (fluxo_h1_pullback_m15, rompimento_h1_reteste_m15):
        completo = regra(v)
        parcial = regra(v.iloc[:9_000])
        comum = parcial.index
        pd.testing.assert_series_equal(completo.loc[comum], parcial, check_freq=False)
