"""R1.2: toda vela diz o lado da cotação (BID, ASK, médio, último negócio ou indefinido), e arquivos antigos continuam legíveis."""

import json
import lzma
import struct
from datetime import date, datetime, timezone

import pandas as pd

from mneme.dados.armazem import ArmazemVelas
from mneme.dados.binance import vela_do_stream
from mneme.dados.dukascopy import ler_dia
from mneme.dados.forex_ao_vivo import velas_yahoo
from mneme.dados.velas import COLUNAS, linha, tabela

AGORA = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)
T0 = int(pd.Timestamp("2026-12-08 10:00", tz="UTC").timestamp() * 1000)


def _vela(minuto: int = 0, **extra) -> dict:
    return linha(T0 + minuto * 60_000, 1.1, 1.2, 1.0, 1.1, 1.0, 1.0, 1, 0.5, None, "teste", **extra)


def test_sem_lado_a_vela_fica_indefinida():
    assert tabela([_vela()])["lado"].tolist() == ["indefinido"]


def test_lado_informado_e_mantido():
    assert tabela([_vela(lado="bid")])["lado"].tolist() == ["bid"]


def test_lado_invalido_vai_para_a_quarentena(tmp_path):
    a = ArmazemVelas(tmp_path)
    assert a.gravar("EURUSD", tabela([_vela(lado="meio")]), AGORA) == 0
    assert (tmp_path / "quarentena" / "EURUSD.jsonl").exists()


def test_arquivo_antigo_sem_a_coluna_continua_legivel_e_aceita_vela_nova(tmp_path):
    antigo = tabela([_vela(0)]).drop(columns=["lado"])
    caminho = tmp_path / "velas_1m" / "EURUSD" / "2026-12-08.parquet"
    caminho.parent.mkdir(parents=True)
    antigo.to_parquet(caminho, index=False)
    a = ArmazemVelas(tmp_path)

    assert a.ler("EURUSD")["lado"].tolist() == ["indefinido"]

    a.gravar("EURUSD", tabela([_vela(1, lado="bid")]), AGORA)
    gravado = pd.read_parquet(caminho)
    assert list(gravado.columns) == COLUNAS
    assert gravado["lado"].tolist() == ["indefinido", "bid"]


def test_quadro_sem_coluna_lado_ainda_grava(tmp_path):
    """Quem monta a tabela sem `lado` (testes e ferramentas antigas) não quebra: a vela entra como indefinida."""
    velas = tabela([_vela()]).drop(columns=["lado"])
    assert ArmazemVelas(tmp_path).gravar("EURUSD", velas, AGORA) == 1


def test_binance_e_ultimo_negocio():
    mensagem = json.dumps({"data": {"k": {"t": T0, "s": "BTCUSDT", "o": "1", "h": "2", "l": "0.5", "c": "1.5", "v": "3",
                                          "q": "4", "n": 5, "V": "1", "x": True}}})
    assert vela_do_stream(mensagem, AGORA)[1]["lado"] == "ultimo"


def test_dukascopy_e_bid():
    bruto = lzma.compress(struct.Struct(">5if").pack(0, 111944, 111944, 111944, 111944, 10.0))
    assert {l["lado"] for l in ler_dia(bruto, "EURUSD", date(2026, 10, 15))} == {"bid"}


def test_yahoo_e_indefinido():
    ts = int(pd.Timestamp("2026-12-08 10:00", tz="UTC").timestamp())
    resposta = {"chart": {"result": [{"timestamp": [ts], "indicators": {"quote": [{"open": [1.1], "high": [1.2], "low": [1.0], "close": [1.1]}]}}]}}
    assert velas_yahoo(resposta, AGORA)["lado"].tolist() == ["indefinido"]
