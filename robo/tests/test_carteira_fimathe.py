import json
from dataclasses import asdict
from datetime import datetime, timedelta, timezone

from mneme.dados.tradingview_xauusd import ArmazemOanda5m, validar_lote
from mneme.estrategias.fimathe import RegraFimathe
from mneme.carteira_fimathe import AcompanhamentoFimathe, proxima_abertura_londres


AGORA = datetime(2026, 11, 24, 7, 55, tzinfo=timezone.utc)
REGRA = RegraFimathe(5, 4, "wicks", 10000, 1, 1.5, 100, .01, 100, .01, .2, .1, 2, 100, 2, 2, 0)
CONFIG = {"schema": 1, "strategy": "fimathe", "symbol": "XAUUSD", "parameters": asdict(REGRA)}


def test_proxima_abertura_londres_respeita_horario_de_verao_e_fim_de_semana():
    inverno = datetime(2026, 11, 24, 7, 55, tzinfo=timezone.utc)
    verao = datetime(2026, 7, 10, 6, 55, tzinfo=timezone.utc)
    sexta_noite = datetime(2026, 11, 27, 18, 0, tzinfo=timezone.utc)
    assert proxima_abertura_londres(inverno) == datetime(2026, 11, 24, 8, 0, tzinfo=timezone.utc)
    assert proxima_abertura_londres(verao) == datetime(2026, 7, 10, 7, 0, tzinfo=timezone.utc)
    assert proxima_abertura_londres(sexta_noite) == datetime(2026, 11, 30, 8, 0, tzinfo=timezone.utc)


def gravar(armazem, precos, inicio):
    velas = []
    for i, (abertura, maxima, minima, fechamento) in enumerate(precos):
        t = inicio + timedelta(minutes=5 * i)
        velas.append({"time": int(t.timestamp() * 1000), "open": abertura, "high": maxima, "low": minima,
                      "close": fechamento, "source": "OANDA:XAUUSD"})
    df = validar_lote({"symbol": "OANDA:XAUUSD", "timeframe": "5", "candles": velas}, inicio + timedelta(minutes=5 * len(velas)))
    armazem.gravar(df)


def test_acompanhamento_persiste_sinais_operacoes_e_resultado_sem_duplicar(tmp_path):
    mercado = tmp_path / "mercado"
    armazem = ArmazemOanda5m(mercado)
    config = tmp_path / "fimathe.json"
    config.write_text(json.dumps(CONFIG), encoding="utf-8")
    inicio = AGORA + timedelta(minutes=5)
    gravar(armazem, [(100, 101, 99, 100)], inicio - timedelta(minutes=10))
    rastreador = AcompanhamentoFimathe(mercado, config, tmp_path / "operacao", relogio=lambda: AGORA)
    assert rastreador.ciclo()["status"] == "aguardando_novas_velas"

    gravar(armazem, [(100, 101, 99, 100)] * 4 + [(100, 104, 99.5, 104), (104, 105, 103, 104), (104, 120, 103, 113)], inicio)
    rastreador.relogio = lambda: inicio + timedelta(minutes=35)
    resultado = rastreador.ciclo()
    assert resultado["status"] == "simulacao"
    assert resultado["fechadas"] == resultado["ganhas"] == 1
    assert resultado["perdidas"] == 0
    assert resultado["lucro_liquido"] > 0
    assert resultado["posicao_aberta"] is None
    eventos = [json.loads(linha) for linha in (tmp_path / "operacao" / "fimathe_xauusd_operacoes.jsonl").read_text().splitlines()]
    assert [e["tipo"] for e in eventos].count("sinal") == 1
    assert [e["tipo"] for e in eventos].count("operacao_aberta") == 1
    assert [e["tipo"] for e in eventos].count("operacao_fechada") == 1
    rastreador.ciclo()
    linhas = (tmp_path / "operacao" / "fimathe_xauusd_operacoes.jsonl").read_text().splitlines()
    assert len(linhas) == len(eventos)


def test_sem_configuracao_completa_apenas_registra_observacao(tmp_path):
    config = tmp_path / "fimathe.json"
    config.write_text(json.dumps({"schema": 1, "strategy": "fimathe", "symbol": "XAUUSD", "parameters": {}}), encoding="utf-8")
    rastreador = AcompanhamentoFimathe(tmp_path / "mercado", config, tmp_path / "operacao", relogio=lambda: AGORA)
    resultado = rastreador.ciclo()
    assert resultado["status"] == "observacao"
    assert resultado["fechadas"] == 0
    assert not (tmp_path / "operacao" / "fimathe_xauusd_operacoes.jsonl").exists()
