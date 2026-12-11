"""Binance como infraestrutura: leitura, assinatura, trava do ambiente real e executor demo. Sem rede: tudo por MockTransport."""

import hashlib
import hmac
import json
from decimal import Decimal
from urllib.parse import parse_qsl, urlencode

import httpx
import pandas as pd
import pytest

from mneme.mercados.adaptadores.binance_conta import ClienteBinance, ErroBinance
from mneme.motor import execucao
from mneme.motor.execucao import ExecutorBinanceDemo, criar_executor
from mneme.motor.risco import Aprovacao, _SO_O_RISCO_CRIA

INFO_FUTUROS = {"symbols": [{"symbol": "BTCUSDT", "filters": [
    {"filterType": "PRICE_FILTER", "tickSize": "0.10"},
    {"filterType": "LOT_SIZE", "stepSize": "0.001", "minQty": "0.001"},
    {"filterType": "MARKET_LOT_SIZE", "stepSize": "0.001", "minQty": "0.001"},
    {"filterType": "MIN_NOTIONAL", "notional": "100"}]}]}


class BinanceFalsa:
    """Responde como a Binance e guarda cada pedido para o teste conferir."""

    def __init__(self, respostas: dict[tuple[str, str], object]):
        self.respostas, self.pedidos = respostas, []

    def __call__(self, pedido: httpx.Request) -> httpx.Response:
        self.pedidos.append(pedido)
        corpo = self.respostas.get((pedido.method, pedido.url.path))
        if corpo is None:
            return httpx.Response(400, json={"code": -1100, "msg": f"sem resposta para {pedido.method} {pedido.url.path}"})
        return httpx.Response(200, json=corpo(pedido) if callable(corpo) else corpo)

    def cliente(self, mercado="futuros", ambiente="demo", chave="k", segredo="s") -> ClienteBinance:
        return ClienteBinance(mercado, ambiente, chave, segredo, httpx.Client(transport=httpx.MockTransport(self)), relogio=lambda: 1_700_000_000.0)

    def params(self, i: int) -> dict:
        return dict(parse_qsl(self.pedidos[i].url.query.decode()))


def test_leitura_publica_sem_chave_e_sem_assinatura():
    falsa = BinanceFalsa({("GET", "/fapi/v1/ticker/price"): {"symbol": "BTCUSDT", "price": "91234.5"},
                          ("GET", "/fapi/v1/premiumIndex"): {"markPrice": "91230", "indexPrice": "91240", "lastFundingRate": "0.0001", "nextFundingTime": 1700003600000},
                          ("GET", "/fapi/v1/openInterest"): {"openInterest": "81234.1"}})
    c = falsa.cliente(ambiente="real", chave=None, segredo=None)
    assert c.preco("BTCUSDT") == 91234.5
    assert c.funding("BTCUSDT")["funding"] == 0.0001
    assert c.open_interest("BTCUSDT") == 81234.1
    assert all("signature" not in p.url.query.decode() and "X-MBX-APIKEY" not in p.headers for p in falsa.pedidos)
    assert falsa.pedidos[0].url.host == "fapi.binance.com"


def test_assinatura_hmac_igual_a_da_documentacao():
    falsa = BinanceFalsa({("GET", "/fapi/v2/balance"): [{"asset": "USDT", "balance": "5000.0"}, {"asset": "BNB", "balance": "0"}]})
    assert falsa.cliente().saldo() == {"USDT": 5000.0}
    p = falsa.params(0)
    assinatura = p.pop("signature")
    assert assinatura == hmac.new(b"s", urlencode(p).encode(), hashlib.sha256).hexdigest()
    assert falsa.pedidos[0].headers["X-MBX-APIKEY"] == "k" and p["timestamp"] == "1700000000000"
    assert falsa.pedidos[0].url.host == "demo-fapi.binance.com"


def test_ambiente_real_nunca_escreve_mesmo_com_chave():
    falsa = BinanceFalsa({})
    c = falsa.cliente(ambiente="real")
    with pytest.raises(PermissionError):
        c.ordem_a_mercado("BTCUSDT", "BUY", Decimal("0.01"))
    with pytest.raises(PermissionError):
        c.ordem_condicional("BTCUSDT", "SELL", "STOP_MARKET", Decimal("90000"))
    with pytest.raises(PermissionError):
        c.cancelar_condicionais("BTCUSDT")
    assert falsa.pedidos == []


def test_conta_sem_chave_explica_qual_variavel_falta():
    with pytest.raises(PermissionError, match="BINANCE_DEMO_API_KEY"):
        BinanceFalsa({}).cliente(chave=None, segredo=None).saldo()


def test_erro_da_binance_chega_com_codigo_e_mensagem():
    with pytest.raises(ErroBinance) as erro:
        BinanceFalsa({}).cliente().preco("XXX")
    assert erro.value.codigo == -1100


def test_regras_arredondam_quantidade_para_baixo_e_preco_no_tick():
    r = BinanceFalsa({("GET", "/fapi/v1/exchangeInfo"): INFO_FUTUROS}).cliente().regras("BTCUSDT")
    assert r.quantidade(0.01999) == Decimal("0.019")
    assert r.preco(90123.456) == Decimal("90123.5")
    assert r.nocional_minimo == Decimal("100")


class DiarioFalso:
    def __init__(self):
        self.registros = []

    def registrar(self, **registro) -> bool:
        self.registros.append(registro)
        return True


def _aprovacao(tamanho=1.0):
    return Aprovacao("e|2026-12-11T12:00:00+00:00", tamanho, _SO_O_RISCO_CRIA)


def _registro(acao="COMPRA", ativo="BTCUSDT", modalidade="com_stop"):
    sinal = {"chave": "e|2026-12-11T12:00:00+00:00", "ativo": ativo, "acao": acao, "preco_referencia": 90000.0, "distancia_stop": 500.0,
             "distancia_alvo": 1000.0, "tempo_max_min": 240, "entrada_em": "2026-12-11T12:01:00+00:00"}
    return {"chave": sinal["chave"], "estrategia": "e", "mercado": "cripto", "ativo": ativo, "modalidade": modalidade, "vela": pd.Timestamp("2026-12-11T12:00Z"),
            "decidido_em": pd.Timestamp("2026-12-11T12:00:40Z"), "latencia_s": 40.0, "direcao": 1 if acao == "COMPRA" else -1, "forca": 0.6, "expectativa": 0.1,
            "evidencia": {}, "motivo": "teste", "contexto": (), "sinal": sinal}


def _falsa_de_execucao():
    return BinanceFalsa({("GET", "/fapi/v1/exchangeInfo"): INFO_FUTUROS,
                         ("POST", "/fapi/v1/order"): lambda p: {"orderId": 11, "status": "FILLED", "avgPrice": "90010.0", "executedQty": dict(parse_qsl(p.url.query.decode()))["quantity"]},
                         ("POST", "/fapi/v1/algoOrder"): lambda p: {"algoId": 20 + len(p.url.query), "algoStatus": "NEW"}})


def test_executor_demo_entra_a_mercado_e_poe_stop_e_alvo_que_fecham_a_posicao():
    falsa, diario = _falsa_de_execucao(), DiarioFalso()
    ex = ExecutorBinanceDemo(diario, falsa.cliente(), usd_por_unidade=10.0)
    assert ex.executar(_aprovacao(2.0), **_registro(), motivos_recusa=()) is True
    entrada, stop, alvo = falsa.params(1), falsa.params(2), falsa.params(3)
    assert (entrada["side"], entrada["type"], entrada["quantity"]) == ("BUY", "MARKET", "0.04")  # 2 unidades × US$ 10 / 500 de stop
    assert (stop["type"], stop["side"], stop["closePosition"], stop["triggerPrice"]) == ("STOP_MARKET", "SELL", "true", "89510")
    assert (alvo["type"], alvo["side"], alvo["triggerPrice"]) == ("TAKE_PROFIT_MARKET", "SELL", "91010")
    gravado = diario.registros[0]
    assert gravado["tipo"] == "operada" and gravado["tamanho"] == 2.0
    assert gravado["sinal"]["binance"]["ambiente"] == "demo" and gravado["sinal"]["binance"]["ordem"] == 11


def test_executor_demo_venda_inverte_os_lados():
    falsa = _falsa_de_execucao()
    ExecutorBinanceDemo(DiarioFalso(), falsa.cliente(), usd_por_unidade=10.0).executar(_aprovacao(), **_registro("VENDA"), motivos_recusa=())
    assert falsa.params(1)["side"] == "SELL"
    assert (falsa.params(2)["side"], falsa.params(2)["triggerPrice"]) == ("BUY", "90510")


def test_executor_demo_sem_aprovacao_do_risco_nao_envia_nada():
    falsa = _falsa_de_execucao()
    with pytest.raises(PermissionError):
        ExecutorBinanceDemo(DiarioFalso(), falsa.cliente(), usd_por_unidade=10.0).executar(object(), **_registro(), motivos_recusa=())
    assert falsa.pedidos == []


def test_executor_demo_abaixo_do_minimo_ou_fora_de_futuros_vira_sombra_com_motivo():
    falsa, diario = _falsa_de_execucao(), DiarioFalso()
    ex = ExecutorBinanceDemo(diario, falsa.cliente(), usd_por_unidade=1.0)  # US$ 0,25 / 500 de stop = 0,0005 BTC: abaixo do mínimo de 0,001
    assert ex.executar(_aprovacao(0.25), **_registro(), motivos_recusa=()) is False
    assert diario.registros[-1]["tipo"] == "sombra" and "mínimo" in diario.registros[-1]["motivos_recusa"][0]
    assert ex.executar(_aprovacao(), **_registro(modalidade="expiracao_fixa"), motivos_recusa=()) is False
    assert "com_stop" in diario.registros[-1]["motivos_recusa"][0]
    assert not any(p.method == "POST" for p in falsa.pedidos)


def test_falha_no_stop_fecha_a_posicao_e_registra_sombra():
    falsa = _falsa_de_execucao()
    del falsa.respostas[("POST", "/fapi/v1/algoOrder")]
    diario = DiarioFalso()
    assert ExecutorBinanceDemo(diario, falsa.cliente(), usd_por_unidade=10.0).executar(_aprovacao(), **_registro(), motivos_recusa=()) is False
    fechamento = [falsa.params(i) for i, p in enumerate(falsa.pedidos) if p.url.path == "/fapi/v1/order"][-1]
    assert (fechamento["side"], fechamento["reduceOnly"]) == ("SELL", "true")
    assert diario.registros[-1]["tipo"] == "sombra" and "stop" in diario.registros[-1]["motivos_recusa"][0]


def test_criar_executor_paper_segue_igual_e_real_continua_proibido(monkeypatch):
    diario = DiarioFalso()
    assert isinstance(criar_executor("paper", diario), execucao.ExecutorPaper)
    with pytest.raises(ValueError):
        criar_executor("real", diario)
    monkeypatch.delenv("BINANCE_DEMO_API_KEY", raising=False)
    with pytest.raises(PermissionError, match="BINANCE_DEMO_API_KEY"):
        criar_executor("demo", diario)


class DiarioComAbertas(DiarioFalso):
    def __init__(self, abertas):
        super().__init__()
        self._abertas = abertas

    def abertas(self):
        return self._abertas


def _aberta(entrada_em="2026-12-11T12:01:00+00:00", com_binance=True):
    sinal = _registro()["sinal"] | {"entrada_em": entrada_em}
    if com_binance:
        sinal["binance"] = {"ambiente": "demo", "quantidade": "0.04"}
    return {"chave": sinal["chave"], "sinal": json.dumps(sinal)}


def test_acompanhar_fecha_por_tempo_so_o_que_passou_do_prazo():
    falsa = BinanceFalsa({("GET", "/fapi/v2/positionRisk"): [{"symbol": "BTCUSDT", "positionAmt": "0.04", "entryPrice": "90010", "unRealizedProfit": "3"}],
                          ("POST", "/fapi/v1/order"): {"orderId": 12}, ("DELETE", "/fapi/v1/algoOpenOrders"): {"code": 200}})
    ex = ExecutorBinanceDemo(DiarioComAbertas([_aberta(), _aberta("2026-12-11T15:59:00+00:00"), _aberta(com_binance=False)]), falsa.cliente())
    assert ex.acompanhar(pd.Timestamp("2026-12-11T16:02Z")) == ["e|2026-12-11T12:00:00+00:00"]
    ordem = [falsa.params(i) for i, p in enumerate(falsa.pedidos) if p.url.path == "/fapi/v1/order"]
    assert len(ordem) == 1 and (ordem[0]["side"], ordem[0]["quantity"], ordem[0]["reduceOnly"]) == ("SELL", "0.04", "true")
    assert any(p.method == "DELETE" for p in falsa.pedidos)


def test_acompanhar_sem_posicao_so_limpa_stop_e_alvo():
    falsa = BinanceFalsa({("GET", "/fapi/v2/positionRisk"): [], ("DELETE", "/fapi/v1/algoOpenOrders"): {"code": 200}})
    ExecutorBinanceDemo(DiarioComAbertas([_aberta()]), falsa.cliente()).acompanhar(pd.Timestamp("2026-12-11T16:02Z"))
    assert [p.method for p in falsa.pedidos] == ["GET", "DELETE"]


def test_executor_demo_recusa_cliente_do_ambiente_real():
    with pytest.raises(PermissionError):
        ExecutorBinanceDemo(DiarioFalso(), BinanceFalsa({}).cliente(ambiente="real"))


def test_id_de_ordem_estavel_entre_execucoes():
    a, b = _falsa_de_execucao(), _falsa_de_execucao()
    for falsa in (a, b):
        ExecutorBinanceDemo(DiarioFalso(), falsa.cliente(), usd_por_unidade=10.0).executar(_aprovacao(), **_registro(), motivos_recusa=())
    assert a.params(1)["newClientOrderId"] == b.params(1)["newClientOrderId"]


def test_ciclo_do_motor_chama_o_acompanhamento_do_executor(tmp_path):
    from mneme.motor.ciclo import Motor
    from mneme.motor.diario import Diario

    chamadas = []
    motor = Motor(tmp_path / "dados", None, Diario(tmp_path / "diario.db"), tmp_path / "modelos", relogio=lambda: pd.Timestamp("2026-12-11T16:02Z").to_pydatetime())
    motor.executor = type("ExecutorQueAcompanha", (), {"acompanhar": lambda self, agora: chamadas.append(agora)})()
    motor.ciclo()
    assert chamadas == [pd.Timestamp("2026-12-11T16:02Z")]


def test_fechamento_de_emergencia_que_falha_nao_derruba_e_avisa():
    falsa = BinanceFalsa({("GET", "/fapi/v1/exchangeInfo"): INFO_FUTUROS})
    chamadas = {"n": 0}

    def entrada_depois_falha(pedido):
        chamadas["n"] += 1
        if chamadas["n"] > 1:
            raise httpx.ConnectError("sem rede")
        return {"orderId": 11, "avgPrice": "90010.0"}

    falsa.respostas[("POST", "/fapi/v1/order")] = entrada_depois_falha
    diario = DiarioFalso()
    assert ExecutorBinanceDemo(diario, falsa.cliente(), usd_por_unidade=10.0).executar(_aprovacao(), **_registro(), motivos_recusa=()) is False
    assert "fechamento falhou" in diario.registros[-1]["motivos_recusa"][0]
