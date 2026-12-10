"""R1.0: medição só de leitura do armazém, para conferir fontes, lacunas e quarentena na A1."""

from datetime import datetime, timezone

import pandas as pd

from mneme.dados.armazem import ArmazemVelas
from mneme.dados.medicao import medir
from mneme.dados.velas import linha, tabela

AGORA = datetime(2026, 12, 20, tzinfo=timezone.utc)


def _velas(inicio: str, minutos: int, origem: str, pular: tuple[int, ...] = ()) -> pd.DataFrame:
    t0 = int(pd.Timestamp(inicio, tz="UTC").timestamp() * 1000)
    return tabela([linha(t0 + i * 60_000, 1.1, 1.2, 1.0, 1.1, 1.0, 1.0, 1, 0.5, None, origem)
                   for i in range(minutos) if i not in pular])


def _arquivos(pasta):
    return sorted(str(p) for p in pasta.rglob("*") if p.is_file())


def test_conta_cada_origem_com_periodo_e_aponta_mistura(tmp_path):
    a = ArmazemVelas(tmp_path)
    a.gravar("XAUUSD", _velas("2026-12-07 10:00", 3, "dukascopy"), AGORA)
    a.gravar("XAUUSD", _velas("2026-12-08 10:00", 2, "binance:PAXGUSDT"), AGORA)

    par = medir(tmp_path)["velas_1m"]["XAUUSD"]

    assert par["velas"] == 5
    assert par["origens"]["dukascopy"] == {"velas": 3, "de": "2026-12-07T10:00:00+00:00", "ate": "2026-12-07T10:02:00+00:00"}
    assert par["origens"]["binance:PAXGUSDT"]["velas"] == 2
    assert par["mistura_de_origens"] is True


def test_separa_lacuna_em_dia_util_de_fim_de_semana(tmp_path):
    a = ArmazemVelas(tmp_path)
    a.gravar("EURUSD", _velas("2026-12-08 10:00", 6, "yahoo", pular=(2, 3)), AGORA)  # terça: 2 minutos faltando
    a.gravar("EURUSD", _velas("2026-12-11 23:59", 1, "yahoo"), AGORA)  # sexta 23:59
    a.gravar("EURUSD", _velas("2026-12-14 00:00", 1, "yahoo"), AGORA)  # segunda: o fim de semana inteiro no meio

    par = medir(tmp_path)["velas_1m"]["EURUSD"]

    assert par["mistura_de_origens"] is False
    assert par["lacunas"]["total"] == 3
    assert par["lacunas"]["em_dia_util"] == 2  # a de terça e a de terça a sexta; a do fim de semana não conta
    assert par["lacunas"]["maior_em_dia_util_min"] > 2


def test_conta_quarentena_e_le_outros_intervalos(tmp_path):
    ArmazemVelas(tmp_path, intervalo_min=60).gravar("EURUSD", _velas("2026-12-08 10:00", 1, "yahoo:1h").assign(
        abertura_em=pd.Timestamp("2026-12-08 10:00", tz="UTC")), AGORA)
    (tmp_path / "quarentena").mkdir()
    (tmp_path / "quarentena" / "EURUSD.jsonl").write_text('{"a": 1}\n{"a": 2}\n', encoding="utf-8")

    medicao = medir(tmp_path)

    assert medicao["velas_1h"]["EURUSD"]["velas"] == 1
    assert medicao["quarentena"] == {"EURUSD": 2}


def test_so_le(tmp_path):
    ArmazemVelas(tmp_path).gravar("BTCUSDT", _velas("2026-12-08 10:00", 3, "ws"), AGORA)
    antes = _arquivos(tmp_path)

    medir(tmp_path)

    assert _arquivos(tmp_path) == antes
