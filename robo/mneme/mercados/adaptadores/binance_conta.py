"""Binance como infraestrutura de dados e execução: mercado, conta e ordens pela API REST oficial (Spot e USDⓈ-M Futures).

O MNEME analisa e decide; este módulo só lê e, no ambiente de demonstração da Binance, envia ordens.

- Leitura pública (preço, velas, livro, funding, open interest, regras do par): sem chave, nos dois ambientes.
- Leitura da conta (saldo, posições, ordens abertas): exige chave. No ambiente real, use uma chave só de leitura.
- Escrita (ordens, cancelamentos): **só no ambiente `demo`** (Binance Demo Trading, dinheiro fictício, mesmo
  motor de casamento). No ambiente `real` toda escrita levanta `PermissionError`, qualquer que seja a chave.
  Ligar o real exige mudar este módulo com autorização do dono, não só a configuração.

Assinatura HMAC-SHA256 da própria documentação da Binance, com `httpx`, que o MNEME já usa. O SDK oficial
(`binance-sdk-*`) foi avaliado e não foi adotado porque depende de biblioteca nativa (`pycryptodome`) que nem todo
ambiente carrega, e as poucas chamadas daqui não justificam a dependência.

Desde dez/2025, stop e alvo de Futures são ordens condicionais do Algo Service (`POST /fapi/v1/algoOrder`).
"""

from __future__ import annotations

import hashlib
import hmac
import os
import time
from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal
from typing import Literal
from urllib.parse import urlencode

import httpx

Mercado = Literal["spot", "futuros"]
Ambiente = Literal["real", "demo"]

BASES: dict[tuple[str, str], str] = {
    ("spot", "real"): "https://api.binance.com",
    ("spot", "demo"): "https://demo-api.binance.com",
    ("futuros", "real"): "https://fapi.binance.com",
    ("futuros", "demo"): "https://demo-fapi.binance.com",
}
PREFIXO = {"spot": "/api/v3", "futuros": "/fapi/v1"}
VARIAVEIS_DE_CHAVE = {"real": ("BINANCE_API_KEY", "BINANCE_API_SECRET"), "demo": ("BINANCE_DEMO_API_KEY", "BINANCE_DEMO_API_SECRET")}
RECV_WINDOW_MS = 5000


class ErroBinance(RuntimeError):
    """Resposta de erro da Binance, com o código e a mensagem originais."""

    def __init__(self, status: int, codigo: int | None, mensagem: str):
        super().__init__(f"Binance {status} {codigo}: {mensagem}")
        self.status, self.codigo, self.mensagem = status, codigo, mensagem


@dataclass(frozen=True)
class RegrasDoPar:
    """Filtros do par: a ordem precisa respeitá-los ou a Binance recusa."""
    simbolo: str
    passo_quantidade: Decimal
    quantidade_minima: Decimal
    passo_preco: Decimal
    nocional_minimo: Decimal

    def quantidade(self, valor: float) -> Decimal:
        """Arredonda para baixo no passo do par: nunca arrisca mais que o pedido."""
        return (Decimal(str(valor)) / self.passo_quantidade).to_integral_value(ROUND_DOWN) * self.passo_quantidade

    def preco(self, valor: float) -> Decimal:
        return (Decimal(str(valor)) / self.passo_preco).to_integral_value() * self.passo_preco


def _texto(d: Decimal) -> str:
    return format(d.normalize(), "f")


class ClienteBinance:
    def __init__(self, mercado: Mercado, ambiente: Ambiente = "real", chave: str | None = None, segredo: str | None = None,
                 cliente: httpx.Client | None = None, relogio=time.time):
        if (mercado, ambiente) not in BASES:
            raise ValueError(f"Mercado/ambiente desconhecido: {mercado}/{ambiente}")
        self.mercado, self.ambiente = mercado, ambiente
        self.base, self.prefixo = BASES[(mercado, ambiente)], PREFIXO[mercado]
        self.chave, self.segredo = chave, segredo
        self.http = cliente or httpx.Client(timeout=10)
        self.relogio = relogio
        self._regras: dict[str, RegrasDoPar] = {}

    @classmethod
    def do_ambiente(cls, mercado: Mercado, ambiente: Ambiente = "real", cliente: httpx.Client | None = None) -> "ClienteBinance":
        """Lê a chave das variáveis de ambiente do ambiente escolhido (.env). Sem chave, só a leitura pública funciona."""
        var_chave, var_segredo = VARIAVEIS_DE_CHAVE[ambiente]
        return cls(mercado, ambiente, os.environ.get(var_chave) or None, os.environ.get(var_segredo) or None, cliente)

    # ---------- transporte ----------

    def _pedir(self, metodo: str, caminho: str, params: dict | None = None, assinado: bool = False):
        if metodo != "GET" and self.ambiente != "demo":
            raise PermissionError("Escrita na Binance só no ambiente demo. O ambiente real é só leitura.")
        params = {k: v for k, v in (params or {}).items() if v is not None}
        cabecalho = {}
        if assinado:
            if not (self.chave and self.segredo):
                raise PermissionError(f"Sem chave da Binance para o ambiente {self.ambiente}: defina {' e '.join(VARIAVEIS_DE_CHAVE[self.ambiente])}.")
            params.update(recvWindow=RECV_WINDOW_MS, timestamp=int(self.relogio() * 1000))
            consulta = urlencode(params)
            params["signature"] = hmac.new(self.segredo.encode(), consulta.encode(), hashlib.sha256).hexdigest()
            cabecalho["X-MBX-APIKEY"] = self.chave
        url = self.base + (caminho if caminho.startswith("/") and caminho.count("/") > 2 and caminho.split("/")[1] in ("api", "fapi") else self.prefixo + caminho)
        resposta = self.http.request(metodo, url, params=params, headers=cabecalho)
        if resposta.status_code >= 400:
            try:
                corpo = resposta.json()
            except ValueError:
                corpo = {}
            raise ErroBinance(resposta.status_code, corpo.get("code"), corpo.get("msg") or resposta.text[:200])
        return resposta.json()

    # ---------- mercado (público) ----------

    def preco(self, simbolo: str) -> float:
        return float(self._pedir("GET", "/ticker/price", {"symbol": simbolo})["price"])

    def velas(self, simbolo: str, intervalo: str = "1m", limite: int = 500) -> list[dict]:
        bruto = self._pedir("GET", "/klines", {"symbol": simbolo, "interval": intervalo, "limit": limite})
        return [{"abertura_ms": int(v[0]), "abertura": float(v[1]), "maxima": float(v[2]), "minima": float(v[3]), "fechamento": float(v[4]),
                 "volume": float(v[5]), "fechamento_ms": int(v[6]), "negocios": int(v[8]), "volume_comprador": float(v[9])} for v in bruto]

    def livro(self, simbolo: str, limite: int = 20) -> dict:
        bruto = self._pedir("GET", "/depth", {"symbol": simbolo, "limit": limite})
        return {"compras": [(float(p), float(q)) for p, q in bruto["bids"]], "vendas": [(float(p), float(q)) for p, q in bruto["asks"]]}

    def funding(self, simbolo: str) -> dict:
        """Futures: preço de marcação, índice, funding vigente e hora do próximo."""
        self._so_futuros()
        b = self._pedir("GET", "/premiumIndex", {"symbol": simbolo})
        return {"marcacao": float(b["markPrice"]), "indice": float(b["indexPrice"]), "funding": float(b["lastFundingRate"]), "proximo_funding_ms": int(b["nextFundingTime"])}

    def open_interest(self, simbolo: str) -> float:
        self._so_futuros()
        return float(self._pedir("GET", "/openInterest", {"symbol": simbolo})["openInterest"])

    def regras(self, simbolo: str) -> RegrasDoPar:
        if simbolo not in self._regras:
            info = self._pedir("GET", "/exchangeInfo", {"symbol": simbolo} if self.mercado == "spot" else None)
            par = next(s for s in info["symbols"] if s["symbol"] == simbolo)
            f = {x["filterType"]: x for x in par["filters"]}
            lote = f.get("MARKET_LOT_SIZE") if self.mercado == "futuros" and Decimal(f.get("MARKET_LOT_SIZE", {}).get("stepSize", "0")) > 0 else f["LOT_SIZE"]
            nocional = f.get("MIN_NOTIONAL") or f.get("NOTIONAL") or {}
            self._regras[simbolo] = RegrasDoPar(simbolo, Decimal(lote["stepSize"]), Decimal(lote["minQty"]), Decimal(f["PRICE_FILTER"]["tickSize"]),
                                                Decimal(str(nocional.get("notional") or nocional.get("minNotional") or "0")))
        return self._regras[simbolo]

    # ---------- conta (chave; só leitura) ----------

    def saldo(self) -> dict[str, float]:
        """Saldos diferentes de zero. Spot: livre + bloqueado. Futures: saldo da carteira por ativo de margem."""
        if self.mercado == "spot":
            conta = self._pedir("GET", "/api/v3/account", {"omitZeroBalances": "true"}, assinado=True)
            return {b["asset"]: float(b["free"]) + float(b["locked"]) for b in conta["balances"] if float(b["free"]) + float(b["locked"])}
        return {b["asset"]: float(b["balance"]) for b in self._pedir("GET", "/fapi/v2/balance", assinado=True) if float(b["balance"])}

    def posicoes(self) -> list[dict]:
        """Futures: posições abertas (quantidade com sinal: positiva comprada, negativa vendida)."""
        self._so_futuros()
        return [{"simbolo": p["symbol"], "quantidade": float(p["positionAmt"]), "entrada": float(p["entryPrice"]), "pnl_aberto": float(p["unRealizedProfit"])}
                for p in self._pedir("GET", "/fapi/v2/positionRisk", assinado=True) if float(p["positionAmt"])]

    def ordens_abertas(self, simbolo: str | None = None) -> list[dict]:
        ordens = self._pedir("GET", "/openOrders", {"symbol": simbolo}, assinado=True)
        if self.mercado == "futuros":
            ordens = ordens + self._pedir("GET", "/openAlgoOrders", {"symbol": simbolo}, assinado=True)
        return ordens

    # ---------- ordens (só demo) ----------

    def ordem_a_mercado(self, simbolo: str, lado: Literal["BUY", "SELL"], quantidade: Decimal, id_cliente: str | None = None, reduzir: bool = False) -> dict:
        params = {"symbol": simbolo, "side": lado, "type": "MARKET", "quantity": _texto(quantidade), "newOrderRespType": "RESULT"}
        if self.mercado == "futuros":
            params.update(newClientOrderId=id_cliente, reduceOnly="true" if reduzir else None)
        else:
            params.update(newClientOrderId=id_cliente)
        return self._pedir("POST", "/order", params, assinado=True)

    def ordem_condicional(self, simbolo: str, lado: Literal["BUY", "SELL"], tipo: Literal["STOP_MARKET", "TAKE_PROFIT_MARKET"], gatilho: Decimal,
                          id_cliente: str | None = None) -> dict:
        """Futures: stop ou alvo que fecha a posição inteira quando o preço de marcação toca o gatilho."""
        self._so_futuros()
        return self._pedir("POST", "/algoOrder", {"algoType": "CONDITIONAL", "symbol": simbolo, "side": lado, "type": tipo, "triggerPrice": _texto(gatilho),
                                                  "closePosition": "true", "workingType": "MARK_PRICE", "priceProtect": "true", "clientAlgoId": id_cliente}, assinado=True)

    def cancelar_condicionais(self, simbolo: str) -> None:
        self._so_futuros()
        self._pedir("DELETE", "/algoOpenOrders", {"symbol": simbolo}, assinado=True)

    def _so_futuros(self) -> None:
        if self.mercado != "futuros":
            raise ValueError("Disponível só em USDⓈ-M Futures.")


def resumo(simbolo: str = "BTCUSDT", ambiente: Ambiente = "real") -> dict:
    """Retrato do mercado e, se houver chave, da conta. Só leitura: serve para conferir a conexão."""
    saida: dict = {}
    for mercado in ("spot", "futuros"):
        c = ClienteBinance.do_ambiente(mercado, ambiente)
        livro = c.livro(simbolo, 5)
        m = {"preco": c.preco(simbolo), "melhor_compra": livro["compras"][0], "melhor_venda": livro["vendas"][0], "ultima_vela_1m": c.velas(simbolo, "1m", 2)[-1]}
        if mercado == "futuros":
            m.update(c.funding(simbolo), open_interest=c.open_interest(simbolo))
        if c.chave and c.segredo:
            m["saldo"] = c.saldo()
            if mercado == "futuros":
                m["posicoes"] = c.posicoes()
        else:
            m["conta"] = f"sem chave ({' e '.join(VARIAVEIS_DE_CHAVE[ambiente])})"
        saida[mercado] = m
    return saida


if __name__ == "__main__":
    import json
    import sys

    from dotenv import load_dotenv

    load_dotenv()
    print(json.dumps(resumo(*(sys.argv[1:3] or ["BTCUSDT"])), indent=2, ensure_ascii=False, default=str))
