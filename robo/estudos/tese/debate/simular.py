"""Operação simulada em velas de 1 min, com taxa, slippage e funding. Serve ao estudo e ao acompanhamento ao vivo. Não envia ordem."""

from __future__ import annotations

import numpy as np
import pandas as pd

from mneme.mercados.liquidacao import liquidar_posicao

from .dossie import CUSTO, STOP_EM_CUSTOS

TAXA, STOP_EXTRA = 5e-4, 5e-4
SLIP = {"BTCUSDT": 2e-4, "ETHUSDT": 2e-4, "SOLUSDT": 3e-4}
ESPERA = 60


def _contas(lado: int, preco: float, saida: float, risco: float, ativo: str, por_stop: bool, funding: float, vezes: float) -> dict:
    lado_custo = TAXA + SLIP[ativo]
    custo = vezes * (lado_custo + (lado_custo + (STOP_EXTRA if por_stop else 0.0)) * saida / preco)
    bruto = lado * (saida / preco - 1)
    liquido = bruto - custo - funding
    return {"bruto": bruto, "custo": custo, "funding": funding, "liquido": liquido, "risco": risco, "r": liquido / risco}


def simular(plano: dict, velas: pd.DataFrame, pronta: pd.Timestamp, ativo: str, horizonte_h: int, funding: pd.Series, vezes_custo: float = 1.0) -> dict:
    """Estados: esperando entrada, não entrou, aberta (com parcial) e encerrada. Frações do preço de entrada; `r` é em risco até o stop."""
    inicio = pronta.ceil("1min")
    vazio = {"entrada": None, "r": 0.0, "bruto": 0.0, "custo": 0.0, "funding": 0.0, "liquido": 0.0, "parcial": False}
    v = velas[velas.index >= inicio]
    if v.empty:
        return vazio | {"estado": "esperando entrada"}
    g = velas.reindex(pd.date_range(inicio, v.index[-1], freq="1min"))
    o, h, l, c = (g[x].to_numpy(float) for x in ("abertura", "maxima", "minima", "fechamento"))
    lado = plano["lado"]
    if plano["tipo"] == "mercado":
        i = 0
    else:
        desce = (plano["tipo"] == "recuo") == (lado > 0)
        toque = np.flatnonzero(l[:ESPERA] <= plano["entrada"] if desce else h[:ESPERA] >= plano["entrada"])
        if not len(toque):
            return vazio | {"estado": "não entrou" if len(o) >= ESPERA else "esperando entrada", "porque": "o preço não chegou à entrada em 1 hora"}
        i = int(toque[0]) + 1
        if i >= len(o):
            return vazio | {"estado": "esperando entrada"}
    preco = float(o[i])
    if np.isnan(preco):
        return vazio | {"estado": "não entrou", "porque": "sem preço no minuto da entrada"}
    d_stop, d_alvo = lado * (preco - plano["stop"]), lado * (plano["alvo"] - preco)
    if d_stop <= 0 or d_alvo <= 0:
        return vazio | {"estado": "não entrou", "porque": "o preço já tinha passado do stop ou do alvo"}
    if d_stop < STOP_EM_CUSTOS * CUSTO[ativo] * preco:
        return vazio | {"estado": "não entrou", "porque": "o preço andou e o stop ficou curto demais para o custo"}
    pos = liquidar_posicao(o, h, l, c, i, horizonte_h * 60, lado, d_stop, d_alvo)
    validos = np.flatnonzero(~np.isnan(c[i:]))
    fim = pos.saida if pos else i + int(validos[-1])
    saida = pos.preco_saida if pos else float(c[fim])
    entrou, saiu = g.index[i], g.index[fim] + pd.Timedelta(minutes=1)
    cobrado = lado * float(funding[(funding.index > entrou) & (funding.index <= saiu)].sum())
    contas = _contas(lado, preco, saida, d_stop / preco, ativo, bool(pos and pos.motivo == "stop"), cobrado, vezes_custo)
    base = {"entrada": preco, "entrada_em": entrou.isoformat(), "preco_atual": saida} | contas
    if pos is None:
        return base | {"estado": "aberta", "parcial": True, "vence_em": (entrou + pd.Timedelta(hours=horizonte_h)).isoformat()}
    return base | {"estado": "encerrada", "parcial": False, "saida_por": pos.motivo, "saida": saida, "saida_em": saiu.isoformat()}
