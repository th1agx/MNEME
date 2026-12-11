"""R1.2: o PAXG gravado como XAUUSD até 11/12/2026 vai para a própria chave, com cópia de segurança e volta possível."""

from datetime import datetime, timezone

import pandas as pd

from mneme.dados.armazem import ArmazemVelas
from mneme.dados.separar_paxg import restaurar, separar
from mneme.dados.velas import linha, tabela

AGORA = datetime(2026, 12, 11, tzinfo=timezone.utc)
CHEGOU = datetime(2026, 12, 8, 10, 30, tzinfo=timezone.utc)


def _velas(inicio: str, minutos: int, origem: str, recebido=None) -> pd.DataFrame:
    t0 = int(pd.Timestamp(inicio, tz="UTC").timestamp() * 1000)
    return tabela([linha(t0 + i * 60_000, 4000.0, 4001.0, 3999.0, 4000.5, 1.0, 1.0, 1, 0.5, recebido, origem) for i in range(minutos)])


def _armazem(tmp_path) -> ArmazemVelas:
    a = ArmazemVelas(tmp_path)
    a.gravar("XAUUSD", _velas("2026-12-07 10:00", 3, "dukascopy"), AGORA)
    a.gravar("XAUUSD", _velas("2026-12-07 11:00", 2, "binance:PAXGUSDT", CHEGOU), AGORA)  # dia misturado
    a.gravar("XAUUSD", _velas("2026-12-08 10:00", 4, "binance:PAXGUSDT", CHEGOU), AGORA)  # dia só de PAXG
    return a


def _arquivos(pasta):
    return {str(p.relative_to(pasta)): p.read_bytes() for p in pasta.rglob("*.parquet")}


def test_sem_aplicar_so_conta(tmp_path):
    _armazem(tmp_path)
    antes = _arquivos(tmp_path)

    r = separar(tmp_path, aplicar=False, agora=AGORA)

    assert r == {"aplicado": False, "dias": 2, "velas_paxg": 6, "movidas": 0, "copia": None}
    assert _arquivos(tmp_path) == antes


def test_aplicar_move_o_paxg_e_mantem_o_ouro(tmp_path):
    a = _armazem(tmp_path)

    r = separar(tmp_path, aplicar=True, agora=AGORA)

    assert r["movidas"] == 6
    ouro = a.ler("XAUUSD")
    assert len(ouro) == 3 and (ouro["origem"] == "dukascopy").all()
    assert not (tmp_path / "velas_1m" / "XAUUSD" / "2026-12-08.parquet").exists()
    paxg = a.ler("PAXGUSDT")
    assert len(paxg) == 6 and (paxg["lado"] == "ultimo").all()
    assert (paxg["recebido_em"] == pd.Timestamp(CHEGOU)).all()  # a hora de chegada original fica


def test_copia_de_seguranca_desfaz_a_separacao(tmp_path):
    _armazem(tmp_path)
    antes = {k: v for k, v in _arquivos(tmp_path).items() if "XAUUSD" in k}

    r = separar(tmp_path, aplicar=True, agora=AGORA)
    restaurar(tmp_path, r["copia"])

    depois = {k: v for k, v in _arquivos(tmp_path).items() if k.startswith("velas_1m")}
    assert {k: v for k, v in depois.items() if "XAUUSD" in k} == antes


def test_rodar_de_novo_nao_faz_nada(tmp_path):
    _armazem(tmp_path)
    separar(tmp_path, aplicar=True, agora=AGORA)
    assert separar(tmp_path, aplicar=True, agora=AGORA) == {"aplicado": True, "dias": 0, "velas_paxg": 0, "movidas": 0, "copia": None}
