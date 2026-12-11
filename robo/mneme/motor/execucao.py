"""Execução. `paper` grava no diário; `demo` também envia a ordem à conta de demonstração da Binance (dinheiro fictício).
Nenhum modo envia ordem real: um executor real precisa de autorização do dono e de mudança neste módulo."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from typing import Protocol

import httpx
import pandas as pd

from .risco import Aprovacao


class Executor(Protocol):
    def executar(self, aprovacao: Aprovacao, **registro) -> bool: ...


class ExecutorPaper:
    """Grava a operação no diário. A apuração usa as velas depois, com a mesma regra para operadas e para sombra."""

    def __init__(self, diario):
        self.diario = diario

    def executar(self, aprovacao: Aprovacao, **registro) -> bool:
        if not isinstance(aprovacao, Aprovacao):
            raise PermissionError("O executor só aceita aprovação do Risk Engine.")
        return self.diario.registrar(**registro, tipo="operada", tamanho=aprovacao.tamanho)


class ExecutorBinanceDemo:
    """Executa a decisão aprovada em USDⓈ-M Futures na Binance Demo Trading: entrada a mercado, stop e alvo condicionais
    que fecham a posição. O diário continua sendo a fonte da apuração; os ids da Binance ficam no `sinal`.

    O tamanho aprovado é risco em unidades da carteira (US$): quantidade = tamanho × `usd_por_unidade` / distância do stop.
    Se a Binance recusar a entrada, ou se o tamanho ficar abaixo do mínimo do par, a decisão vira sombra com o motivo.
    Se recusar o stop ou o alvo, a posição é fechada na hora: nunca fica posição aberta sem stop.
    """

    def __init__(self, diario, cliente, usd_por_unidade: float = 1.0):
        if cliente.ambiente != "demo" or cliente.mercado != "futuros":
            raise PermissionError("O executor Binance só opera USDⓈ-M Futures no ambiente demo.")
        self.diario, self.cliente, self.usd_por_unidade = diario, cliente, usd_por_unidade

    def executar(self, aprovacao: Aprovacao, **registro) -> bool:
        if not isinstance(aprovacao, Aprovacao):
            raise PermissionError("O executor só aceita aprovação do Risk Engine.")
        sinal = dict(registro.pop("sinal"))
        registro.pop("motivos_recusa", None)

        def sombra(motivo: str) -> bool:
            self.diario.registrar(**registro, sinal=sinal, motivos_recusa=(motivo,), tipo="sombra", tamanho=1.0)
            return False

        if registro["modalidade"] != "com_stop":
            return sombra(f"binance demo: só executa a modalidade com_stop, não {registro['modalidade']}")
        simbolo, direcao = sinal["ativo"], 1 if sinal["acao"] == "COMPRA" else -1
        lado, oposto = ("BUY", "SELL") if direcao == 1 else ("SELL", "BUY")
        try:
            regras = self.cliente.regras(simbolo)
        except (RuntimeError, httpx.HTTPError, StopIteration) as erro:
            return sombra(f"binance demo: par {simbolo} indisponível ({erro})")
        quantidade = regras.quantidade(aprovacao.tamanho * self.usd_por_unidade / float(sinal["distancia_stop"]))
        if quantidade < regras.quantidade_minima or quantidade * Decimal(str(sinal["preco_referencia"])) < regras.nocional_minimo:
            return sombra(f"binance demo: tamanho {quantidade} abaixo do mínimo do par ({regras.quantidade_minima} e US$ {regras.nocional_minimo})")
        base_id = "mn" + hashlib.sha256(registro["chave"].encode()).hexdigest()[:20]
        try:
            entrada = self.cliente.ordem_a_mercado(simbolo, lado, quantidade, base_id + "e")
        except (RuntimeError, httpx.HTTPError) as erro:
            return sombra(f"binance demo recusou a entrada: {erro}")
        preco = float(entrada.get("avgPrice") or 0) or float(sinal["preco_referencia"])
        try:
            stop = self.cliente.ordem_condicional(simbolo, oposto, "STOP_MARKET", regras.preco(preco - direcao * float(sinal["distancia_stop"])), base_id + "s")
            alvo = self.cliente.ordem_condicional(simbolo, oposto, "TAKE_PROFIT_MARKET", regras.preco(preco + direcao * float(sinal["distancia_alvo"])), base_id + "a")
        except (RuntimeError, httpx.HTTPError) as erro:
            if self._fechar(simbolo, oposto, quantidade):
                return sombra(f"binance demo recusou stop ou alvo; posição fechada a mercado: {erro}")
            return sombra(f"binance demo recusou stop ou alvo e o fechamento falhou, posição pode estar aberta sem stop: {erro}")
        sinal["binance"] = {"ambiente": "demo", "ordem": entrada.get("orderId"), "quantidade": str(quantidade), "preco_entrada": preco,
                            "stop": stop.get("algoId"), "alvo": alvo.get("algoId")}
        return self.diario.registrar(**registro, sinal=sinal, motivos_recusa=(), tipo="operada", tamanho=aprovacao.tamanho)

    def acompanhar(self, agora: pd.Timestamp) -> list[str]:
        """Fecha a mercado as operações demo que passaram do tempo máximo e tira o stop e o alvo que sobraram.
        Stop e alvo a Binance executa sozinha. Devolve as chaves fechadas por tempo."""
        fechadas = []
        for linha in self.diario.abertas():
            sinal = json.loads(linha["sinal"] or "{}")
            binance = sinal.get("binance")
            if not binance or agora < pd.Timestamp(sinal["entrada_em"]) + pd.Timedelta(minutes=int(sinal["tempo_max_min"])):
                continue
            oposto = "SELL" if sinal["acao"] == "COMPRA" else "BUY"
            try:
                aberta = next((p for p in self.cliente.posicoes() if p["simbolo"] == sinal["ativo"]), None)
            except (RuntimeError, httpx.HTTPError):
                continue
            if aberta and (aberta["quantidade"] > 0) == (oposto == "SELL"):
                self._fechar(sinal["ativo"], oposto, min(Decimal(binance["quantidade"]), Decimal(str(abs(aberta["quantidade"])))))
            else:
                self._cancelar(sinal["ativo"])
            fechadas.append(linha["chave"])
        return fechadas

    def _fechar(self, simbolo: str, lado: str, quantidade: Decimal) -> bool:
        """Fecha a mercado e tira stop e alvo. Nunca levanta erro: um fechamento falho não pode parar o motor."""
        try:
            self.cliente.ordem_a_mercado(simbolo, lado, quantidade, reduzir=True)
            return True
        except (RuntimeError, httpx.HTTPError):
            return False
        finally:
            self._cancelar(simbolo)

    def _cancelar(self, simbolo: str) -> None:
        try:
            self.cliente.cancelar_condicionais(simbolo)
        except (RuntimeError, httpx.HTTPError):
            pass


def criar_executor(modo: str, diario) -> Executor:
    if modo == "paper":
        return ExecutorPaper(diario)
    if modo == "demo":
        from ..mercados.adaptadores.binance_conta import ClienteBinance

        cliente = ClienteBinance.do_ambiente("futuros", "demo")
        if not (cliente.chave and cliente.segredo):
            raise PermissionError("Modo demo sem chave: defina BINANCE_DEMO_API_KEY e BINANCE_DEMO_API_SECRET (Binance Demo Trading) no .env.")
        return ExecutorBinanceDemo(diario, cliente)
    raise ValueError(f"Modo '{modo}' sem executor: só existem o simulado (paper) e a demonstração da Binance (demo). A execução real exige autorização do dono.")
