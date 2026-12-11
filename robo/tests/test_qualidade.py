"""R1.3: relatório diário de qualidade por instrumento. Só registra: nada é recusado ou corrigido por ele."""

import json
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

from mneme.dados.armazem import ArmazemVelas
from mneme.dados.qualidade import relatorio_dia
from mneme.dados.velas import linha, tabela

TERCA, SABADO = date(2026, 12, 8), date(2026, 12, 12)
DEPOIS = datetime(2026, 12, 20, tzinfo=timezone.utc)


def _dia(dia: date, precos=None, pular=(), origem="yahoo", atraso_s=None) -> pd.DataFrame:
    t0 = pd.Timestamp(dia, tz="UTC")
    linhas = []
    for i in range(1440):
        if i in pular:
            continue
        p = 1.1 if precos is None else precos[i]
        abertura = t0 + pd.Timedelta(minutes=i)
        recebido = None if atraso_s is None else (abertura + pd.Timedelta(minutes=1, seconds=atraso_s)).to_pydatetime()
        linhas.append(linha(int(abertura.timestamp() * 1000), p, p + 1e-4, p - 1e-4, p, 0.0, 0.0, 0, 0.0, recebido, origem))
    return tabela(linhas)


def test_conta_o_que_faltou_dentro_da_sessao(tmp_path):
    ArmazemVelas(tmp_path).gravar("EURUSD", _dia(TERCA, pular=(600, 601)), DEPOIS)

    r = relatorio_dia(tmp_path, TERCA)["EURUSD"]

    assert r["sessao"] == "forex_24x5"
    assert r["esperadas"] == 1440 and r["recebidas"] == 1438
    assert r["faltando_em_sessao"] == 2
    assert r["lacunas_em_sessao"] == 1 and r["maior_lacuna_min"] == 2
    assert r["origens"] == {"yahoo": 1438} and r["lados"] == {"indefinido": 1438}


def test_vela_com_mercado_fechado_e_apontada(tmp_path):
    ArmazemVelas(tmp_path).gravar("EURUSD", _dia(SABADO).iloc[:3], DEPOIS)

    r = relatorio_dia(tmp_path, SABADO)["EURUSD"]

    assert r["esperadas"] == 0 and r["fora_de_sessao"] == 3 and r["faltando_em_sessao"] == 0


def test_conta_a_quarentena_do_dia(tmp_path):
    ruim = _dia(TERCA).iloc[:1].assign(maxima=0.5)  # máxima abaixo da abertura
    ArmazemVelas(tmp_path).gravar("EURUSD", pd.concat([ruim, _dia(TERCA).iloc[1:]]), DEPOIS)

    assert relatorio_dia(tmp_path, TERCA)["EURUSD"]["recusadas"] == 1


def test_mede_o_atraso_de_chegada(tmp_path):
    ArmazemVelas(tmp_path).gravar("EURUSD", _dia(TERCA, atraso_s=30), DEPOIS)

    atraso = relatorio_dia(tmp_path, TERCA)["EURUSD"]["atraso_s"]

    assert atraso == {"mediana": 30.0, "maximo": 30.0}


def test_historico_importado_nao_tem_atraso(tmp_path):
    ArmazemVelas(tmp_path).gravar("EURUSD", _dia(TERCA), DEPOIS)
    assert relatorio_dia(tmp_path, TERCA)["EURUSD"]["atraso_s"] is None


def test_aponta_salto_de_preco(tmp_path):
    precos = 1.1 + np.random.default_rng(0).normal(0, 1e-5, 1440).cumsum()
    precos[700:] *= 1.05  # salto de 5 % de um minuto para o outro
    ArmazemVelas(tmp_path).gravar("EURUSD", _dia(TERCA, precos=precos), DEPOIS)

    r = relatorio_dia(tmp_path, TERCA)["EURUSD"]

    assert r["saltos"] == 1 and r["saltos_em"] == ["2026-12-08T11:40:00+00:00"]


def test_aponta_preco_parado(tmp_path):
    precos = 1.1 + np.arange(1440) * 1e-5
    precos[100:140] = precos[99]
    velas = _dia(TERCA, precos=precos)
    parado = velas.index[100:140]
    velas.loc[parado, ["maxima", "minima"]] = precos[99]  # vela sem nenhum movimento, igual ao fechamento anterior
    ArmazemVelas(tmp_path).gravar("EURUSD", velas, DEPOIS)

    assert relatorio_dia(tmp_path, TERCA)["EURUSD"]["parado_max_min"] == 40


def test_grava_o_relatorio_sem_mexer_nas_velas(tmp_path):
    ArmazemVelas(tmp_path).gravar("BTCUSDT", _dia(TERCA, origem="ws"), DEPOIS)
    velas = sorted((tmp_path / "velas_1m").rglob("*.parquet"))
    antes = [a.read_bytes() for a in velas]

    relatorio_dia(tmp_path, TERCA, gravar=True)

    assert [a.read_bytes() for a in velas] == antes
    salvo = json.loads((tmp_path / "qualidade" / "2026-12-08.json").read_text(encoding="utf-8"))
    assert salvo["BTCUSDT"]["sessao"] == "24x7" and salvo["BTCUSDT"]["esperadas"] == 1440


def test_par_fora_do_catalogo_entra_marcado(tmp_path):
    ArmazemVelas(tmp_path).gravar("DOGEUSDT", _dia(TERCA, origem="ws").iloc[:10], DEPOIS)

    r = relatorio_dia(tmp_path, TERCA)["DOGEUSDT"]

    assert r["fora_do_catalogo"] is True and r["esperadas"] is None and r["recebidas"] == 10


def test_dia_sem_vela_de_um_instrumento_do_catalogo_aparece_zerado(tmp_path):
    ArmazemVelas(tmp_path).gravar("EURUSD", _dia(TERCA - timedelta(days=1)).iloc[:5], DEPOIS)

    r = relatorio_dia(tmp_path, TERCA)["EURUSD"]

    assert r["recebidas"] == 0 and r["faltando_em_sessao"] == 1440
