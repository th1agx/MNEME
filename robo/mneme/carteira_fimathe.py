"""Acompanha a Fimathe M5 do XAUUSD em carteira simulada e mantém um diário append-only."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import signal
import time as clock
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

import pandas as pd

from .config import PASTA_DADOS
from .dados.tradingview_xauusd import ArmazemOanda5m
from .estrategias.fimathe import RegraFimathe, VelaFimathe, simular

log = logging.getLogger("mneme.carteira_fimathe")
INTERVALO = timedelta(minutes=5)
LONDRES = ZoneInfo("Europe/London")


def proxima_abertura_londres(depois: datetime) -> datetime:
    """Próxima vela de 08:00 local, respeitando horário de verão e fins de semana."""
    local = depois.astimezone(LONDRES)
    dia = local.date()
    abertura = datetime.combine(dia, time(8, 0), LONDRES)
    if abertura < local:
        dia += timedelta(days=1)
        abertura = datetime.combine(dia, time(8, 0), LONDRES)
    while abertura.weekday() >= 5:
        dia += timedelta(days=1)
        abertura = datetime.combine(dia, time(8, 0), LONDRES)
    return abertura.astimezone(timezone.utc)


class AcompanhamentoFimathe:
    def __init__(self, mercado: Path | str, configuracao: Path | str, operacao: Path | str,
                 relogio: Callable[[], datetime] = lambda: datetime.now(timezone.utc)):
        self.velas = ArmazemOanda5m(mercado)
        self.configuracao = Path(configuracao)
        self.operacao = Path(operacao)
        self.estado_path = self.operacao / "fimathe_xauusd_estado.json"
        self.relatorio_path = self.operacao / "fimathe_xauusd_status.json"
        self.diario_path = self.operacao / "fimathe_xauusd_operacoes.jsonl"
        self.batimento = self.operacao / "fimathe_xauusd.batimento"
        self.relogio = relogio

    @staticmethod
    def _escrever_json(caminho: Path, dados: dict) -> None:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        temporario = caminho.with_suffix(".tmp")
        temporario.write_text(json.dumps(dados, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
        os.replace(temporario, caminho)

    def _estado(self) -> dict | None:
        try:
            return json.loads(self.estado_path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return None

    def _ids_gravados(self) -> set[str]:
        ids: set[str] = set()
        if not self.diario_path.exists():
            return ids
        with self.diario_path.open(encoding="utf-8") as arquivo:
            for linha in arquivo:
                try:
                    ids.add(json.loads(linha)["id"])
                except (json.JSONDecodeError, KeyError):
                    continue
        return ids

    def _evento(self, ids: set[str], sessao: str, tipo: str, chave: str, dados: dict, agora: datetime) -> None:
        event_id = f"{sessao}:{tipo}:{chave}"
        if event_id in ids:
            return
        evento = {"id": event_id, "sessao": sessao, "tipo": tipo, "registrado_em": agora.isoformat(), **dados}
        self.diario_path.parent.mkdir(parents=True, exist_ok=True)
        with self.diario_path.open("a", encoding="utf-8") as arquivo:
            arquivo.write(json.dumps(evento, ensure_ascii=False, allow_nan=False) + "\n")
        ids.add(event_id)

    def _salvar(self, relatorio: dict, agora: datetime) -> dict:
        self._escrever_json(self.relatorio_path, relatorio)
        self.batimento.parent.mkdir(parents=True, exist_ok=True)
        self.batimento.write_text(agora.isoformat(), encoding="utf-8")
        return relatorio

    def _observacao(self, agora: datetime, motivo: str, velas: int = 0) -> dict:
        return self._salvar({"status": "observacao", "ativo": "OANDA:XAUUSD", "tempo": "M5", "motivo": motivo,
                             "velas_lidas": velas, "atualizado_em": agora.isoformat(), "fechadas": 0, "ganhas": 0,
                             "perdidas": 0, "taxa_acerto_pct": None, "lucro_liquido": 0.0,
                             "posicao_aberta": None}, agora)

    def ciclo(self) -> dict:
        agora = self.relogio()
        try:
            config = json.loads(self.configuracao.read_text(encoding="utf-8-sig"))
            if not isinstance(config, dict) or config.get("schema") != 1 or config.get("strategy") != "fimathe" or config.get("symbol") != "XAUUSD":
                return self._observacao(agora, "A configuração precisa ser Fimathe para XAUUSD.")
            parametros = config.get("parameters")
            if not isinstance(parametros, dict):
                return self._observacao(agora, "Exporte os parâmetros da configuração Fimathe.")
            regra = RegraFimathe.das_configuracoes(parametros)
            if regra is None:
                return self._observacao(agora, "Exporte a configuração Fimathe completa, incluindo custos e risco.")
            if regra.timeframe_minutes != 5 or regra.channel_candles != 4:
                return self._observacao(agora, "Este acompanhamento usa M5 e canal das quatro velas configuradas.")
        except FileNotFoundError:
            return self._observacao(agora, "Aguardando o JSON exportado em Configurações → Fimathe.")
        except (json.JSONDecodeError, TypeError, ValueError) as erro:
            return self._observacao(agora, f"Configuração inválida: {erro}.")

        candles = self.velas.ler()
        if candles.empty:
            return self._observacao(agora, "Aguardando as primeiras velas M5 do TradingView.")
        fingerprint = hashlib.sha256(json.dumps(config, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        estado = self._estado()
        if estado is None or estado.get("config_sha256") != fingerprint:
            ultima = pd.Timestamp(candles.index[-1]).to_pydatetime()
            inicio = proxima_abertura_londres(ultima + INTERVALO)
            estado = {"config_sha256": fingerprint, "inicio": inicio.isoformat(),
                      "criada_em": agora.isoformat(), "sessao": f"{fingerprint[:16]}-{int(ultima.timestamp())}"}
            self._escrever_json(self.estado_path, estado)
            return self._salvar({"status": "aguardando_novas_velas", "ativo": "OANDA:XAUUSD", "tempo": "M5",
                                 "motivo": "Acompanhamento iniciado; contará as quatro velas da próxima abertura de Londres e operações posteriores.",
                                 "inicio": estado["inicio"], "atualizado_em": agora.isoformat(), "velas_lidas": 0,
                                 "fechadas": 0, "ganhas": 0, "perdidas": 0, "taxa_acerto_pct": None,
                                 "lucro_liquido": 0.0, "posicao_aberta": None}, agora)

        inicio = pd.Timestamp(estado["inicio"])
        nativas = candles.loc[candles.index >= inicio]
        if len(nativas) < regra.channel_candles + 1:
            return self._salvar({"status": "coletando_velas", "ativo": "OANDA:XAUUSD", "tempo": "M5",
                                 "motivo": "Aguardando velas suficientes para formar o canal e confirmar um rompimento.",
                                 "inicio": estado["inicio"], "atualizado_em": agora.isoformat(), "velas_lidas": len(nativas),
                                 "necessarias": regra.channel_candles + 1, "fechadas": 0, "ganhas": 0,
                                 "perdidas": 0, "taxa_acerto_pct": None, "lucro_liquido": 0.0,
                                 "posicao_aberta": None}, agora)

        velas = [VelaFimathe(t.to_pydatetime(), float(l.abertura), float(l.maxima), float(l.minima), float(l.fechamento))
                 for t, l in nativas.iterrows()]
        resultado = simular(velas, regra, session_timezone=LONDRES)
        metrics = resultado["metrics"]
        ids = self._ids_gravados()
        sessao = estado["sessao"]
        for sinal in resultado["signals"]:
            self._evento(ids, sessao, "sinal", f"{sinal['time']}:{sinal['side']}",
                         {"lado": sinal["side"], "sinal_em": sinal["time"]}, agora)
        for trade in resultado["trades"]:
            aberto = {"lado": trade["side"], "aberta_em": trade["opened_at"], "entrada": trade["entry"],
                      "stop": trade["stop"], "alvo": trade["target"], "lotes": trade["lots"],
                      "risco_planejado": trade["planned_risk"], "tamanho_pip": regra.pip_size}
            self._evento(ids, sessao, "operacao_aberta", trade["opened_at"], aberto, agora)
            fechada = {"lado": trade["side"], "aberta_em": trade["opened_at"], "fechada_em": trade["closed_at"],
                       "entrada": trade["entry"], "saida": trade["exit"], "stop": trade["stop"], "alvo": trade["target"],
                       "lotes": trade["lots"], "lucro_liquido": trade["profit"], "custos": trade["fees"],
                       "tamanho_pip": regra.pip_size, "pips_movimento": trade["pips_movement"],
                       "pips_liquidos_por_lote": trade["pips_net"],
                       "motivo_saida": trade["reason"]}
            self._evento(ids, sessao, "operacao_fechada", trade["opened_at"], fechada, agora)

        aberta = resultado["position"]
        if aberta:
            aberto = {"lado": aberta["side"], "aberta_em": aberta["opened_at"], "entrada": aberta["entry"],
                      "stop": aberta["stop"], "alvo": aberta["target"], "lotes": aberta["lots"],
                      "risco_planejado": aberta["planned_risk"],
                      "lucro_flutuante": round(float(metrics["equity"] - metrics["balance"]), 2),
                      "pips_flutuantes_por_lote": (round(float(metrics["equity"] - metrics["balance"])
                                                          / (aberta["lots"] * regra.contract_size * regra.pip_size), 2)
                                                    if regra.pip_size else None)}
            self._evento(ids, sessao, "operacao_aberta", aberta["aberta_em"], aberto, agora)
        report = {"status": "simulacao", "ativo": "OANDA:XAUUSD", "tempo": "M5", "fonte": "TradingView OANDA",
                  "inicio": estado["inicio"], "atualizado_em": agora.isoformat(), "velas_lidas": len(velas),
                  "configuracao_sha256": fingerprint, "fechadas": metrics["closed"], "ganhas": metrics["wins"],
                  "perdidas": metrics["closed"] - metrics["wins"], "taxa_acerto_pct": metrics["accuracy_pct"],
                  "tamanho_pip": regra.pip_size,
                  "pips_liquidos_por_lote_total": (round(float(metrics["net_pips"]), 2)
                                                   if metrics["net_pips"] is not None else None),
                  "pips_movimento_total": (round(float(metrics["movement_pips"]), 2)
                                           if metrics["movement_pips"] is not None else None),
                  "lucro_liquido": round(float(metrics["net_profit"]), 2), "saldo_simulado": round(float(metrics["balance"]), 2),
                  "patrimonio_simulado": round(float(metrics["equity"]), 2),
                  "rebaixamento_maximo_pct": metrics["max_drawdown_pct"], "canal": resultado["channel"],
                  "sinal_pendente": resultado["pending_signal"], "posicao_aberta": aberta,
                  "ultimas_operacoes": [{"lado": t["side"], "aberta_em": t["opened_at"], "fechada_em": t["closed_at"],
                                         "lucro_liquido": round(float(t["profit"]), 2),
                                         "pips_movimento": (round(float(t["pips_movement"]), 2)
                                                            if t["pips_movement"] is not None else None),
                                         "pips_liquidos_por_lote": (round(float(t["pips_net"]), 2)
                                                                    if t["pips_net"] is not None else None),
                                         "saida": t["reason"]}
                                        for t in resultado["trades"][-20:]],
                  "validacao": "Simulado ao vivo; não é validação histórica nem garantia de lucro."}
        return self._salvar(report, agora)


def main() -> None:
    parser = argparse.ArgumentParser(prog="mneme.carteira_fimathe")
    parser.add_argument("--mercado", default=os.getenv("MNEME_DADOS_MERCADO", str(PASTA_DADOS / "mercado")))
    parser.add_argument("--operacao", default=os.getenv("MNEME_OPERACAO", str(PASTA_DADOS / "operacao")))
    parser.add_argument("--config", default=os.getenv("MNEME_FIMATHE_CONFIG", str(PASTA_DADOS / "operacao" / "fimathe_xauusd_config.json")))
    parser.add_argument("--uma-vez", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    rastreador = AcompanhamentoFimathe(args.mercado, args.config, args.operacao)
    parar = {"sim": False}
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: parar.update(sim=True))
    while not parar["sim"]:
        try:
            status = rastreador.ciclo()
            log.info("Fimathe XAUUSD M5 · %s · fechadas %d · lucro líquido %+.2f · %s",
                     status["status"], status.get("fechadas", 0), status.get("lucro_liquido", 0), status.get("motivo", ""))
        except Exception:
            log.exception("Ciclo de acompanhamento Fimathe falhou.")
        if args.uma_vez:
            break
        clock.sleep(15)


if __name__ == "__main__":
    main()
