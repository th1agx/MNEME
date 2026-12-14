"""P1 (estudos/e9/rodar_p1.py): proteção de período, disponibilidade dos dados e critério com linha de base zero.

Só dados sintéticos em tmp_path: nenhum teste lê `dados/binance_vision`.
"""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

CAMINHO = Path(__file__).resolve().parents[1] / "estudos" / "e9" / "rodar_p1.py"
_spec = importlib.util.spec_from_file_location("rodar_p1", CAMINHO)
p1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(p1)


def _metrics(arq: Path, horas: list[str]) -> None:
    arq.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"create_time": horas, "symbol": "BTCUSDT", "sum_open_interest": 100.0, "sum_open_interest_value": 1.0,
                  "count_toptrader_long_short_ratio": 1.0, "sum_toptrader_long_short_ratio": 1.5, "count_long_short_ratio": 1.4,
                  "sum_taker_long_short_vol_ratio": 1.0}).to_csv(arq, index=False)


def test_arquivo_de_confirmacao_nunca_e_aberto(tmp_path):
    pasta = tmp_path / "metrics" / "BTCUSDT"
    _metrics(pasta / "BTCUSDT-metrics-2026-01-31.csv", ["2026-01-31 00:00:00"])
    # Texto que quebraria a leitura: se algum destes arquivos fosse aberto, o teste falharia com erro de leitura.
    for nome in ("BTCUSDT-metrics-2026-02-01.csv", "BTCUSDT-metrics-2026-03-10.csv", "BTCUSDT-metrics-sem-data.csv"):
        (pasta / nome).write_text("isto não é um csv\x00\x01 ,,,\n\"", encoding="utf-8")
    assert [a.name for a in p1._csvs(pasta)] == ["BTCUSDT-metrics-2026-01-31.csv"]
    m = p1.ler_metrics(pasta)
    assert len(m) == 1


def test_mes_de_confirmacao_das_velas_fica_fora(tmp_path):
    pasta = tmp_path / "klines_1m" / "BTCUSDT"
    pasta.mkdir(parents=True)
    ms = int(pd.Timestamp("2026-01-31 23:58", tz="UTC").timestamp() * 1000)
    (pasta / "BTCUSDT-1m-2026-01.csv").write_text(f"{ms},10,11,9,10.5,1,{ms+59999},1,1,1,1,0\n", encoding="utf-8")
    (pasta / "BTCUSDT-1m-2026-02.csv").write_text("lixo", encoding="utf-8")
    v = p1.ler_klines(pasta)
    assert v.index.max() < p1.FIM


def test_linha_do_proprio_arquivo_depois_do_fim_e_cortada(tmp_path):
    """Arquivo diário de 2026-01-31 com uma linha de 2026-02-01 (não deveria existir): a linha não entra, nem deslocada em 5 min."""
    pasta = tmp_path / "metrics" / "BTCUSDT"
    _metrics(pasta / "BTCUSDT-metrics-2026-01-31.csv", ["2026-01-31 23:55:00", "2026-02-01 00:00:00"])
    m = p1.ler_metrics(pasta)
    assert list(m.index) == [pd.Timestamp("2026-02-01 00:00:00", tz="UTC")]  # a de 23:55, já com +5 min; a de 00:00 caiu
    assert m.index.max() <= p1.FIM


def test_metrics_so_vale_5_min_depois_da_marca(tmp_path):
    pasta = tmp_path / "metrics" / "BTCUSDT"
    _metrics(pasta / "BTCUSDT-metrics-2026-01-10.csv", ["2026-01-10 12:00:00"])
    assert p1.ler_metrics(pasta).index[0] == pd.Timestamp("2026-01-10 12:05:00", tz="UTC")


def test_asof_lacuna_vira_sem_sinal():
    fonte = pd.Series([1.0], index=[pd.Timestamp("2025-01-01 00:00", tz="UTC")])
    grade = pd.DatetimeIndex([pd.Timestamp("2025-01-01 00:01", tz="UTC"), pd.Timestamp("2025-01-01 00:10", tz="UTC")])
    r = p1.asof(fonte, grade, pd.Timedelta(minutes=2))
    assert r.iloc[0] == 1.0 and np.isnan(r.iloc[1])


def test_profundidade_lado_negativo_e_compra(tmp_path):
    pasta = tmp_path / "bookDepth" / "BTCUSDT"
    pasta.mkdir(parents=True)
    linhas = [("2026-01-10 00:00:02", -1.0, 1.0, 300.0), ("2026-01-10 00:00:02", 1.0, 1.0, 100.0), ("2026-01-10 00:00:02", 2.0, 1.0, 999.0)]
    pd.DataFrame(linhas, columns=["timestamp", "percentage", "depth", "notional"]).to_csv(pasta / "BTCUSDT-bookDepth-2026-01-10.csv", index=False)
    s = p1.ler_profundidade(pasta)
    assert s.iloc[0] == pytest.approx(0.5)  # (300 - 100) / (300 + 100): mais compra que venda


# --- critério e linha de base ---------------------------------------------------------------------------------------------

def _crit(base_bps, com_base, liquido=1.0, **troca):
    args = dict(n=300, inferior=0.1, blocos_bps=[1, 1, 1, -1], atraso_bps=0.5, liquido=liquido, base_bps=base_bps, com_base=com_base)
    args.update(troca)
    return p1.criterio(**args)


def test_linha_de_base_zero_nao_e_tratada_como_ausente():
    assert _crit(base_bps=0.0, com_base=True, liquido=1.0) is True
    assert _crit(base_bps=0.0, com_base=True, liquido=-1.0, inferior=0.1) is False


def test_linha_de_base_sem_medicao_reprova_e_hipotese_sem_base_ignora():
    assert _crit(base_bps=None, com_base=True) is False
    assert _crit(base_bps=None, com_base=False) is True


def _serie_que_sobe(monkeypatch):
    """40 dias em que o preço sobe sempre (~50 bps a cada 15 min): um sinal comprado a cada 20 min ganha sempre, bem acima do custo de 10 bps."""
    idx = pd.date_range("2025-01-01", periods=60 * 24 * 40, freq="1min", tz="UTC")
    preco = pd.Series(100.0 * np.exp(np.linspace(0, 20.0, len(idx))), index=idx)
    v = pd.DataFrame({"abertura": preco, "fechamento": preco})
    sinal = pd.Series(0, index=pd.date_range(idx[0], idx[-1], freq="5min"))
    sinal.iloc[::4] = 1
    monkeypatch.setattr(p1, "INICIO", idx[0])
    monkeypatch.setattr(p1, "FIM", idx[-1] + pd.Timedelta(minutes=1))
    return v, sinal


def test_celula_passa_sem_linha_de_base(monkeypatch):
    v, sinal = _serie_que_sobe(monkeypatch)
    r = p1.celula(sinal, v, 15, np.random.default_rng(1), None)
    assert r["n"] >= 200 and r["liquido_bps"] > 0
    assert r["passa"] is True


def test_celula_com_base_sem_nenhuma_operacao_nao_passa(monkeypatch):
    """Base sem operação = sem medição. Reprova de forma explícita, em vez de depender de um `or inf`."""
    v, sinal = _serie_que_sobe(monkeypatch)
    r = p1.celula(sinal, v, 15, np.random.default_rng(1), pd.Series(0, index=sinal.index))
    assert r["linha_de_base_liquido_bps"] is None
    assert r["passa"] is False
