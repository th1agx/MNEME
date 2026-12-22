"""Dossiê do D1: contexto (H4, H1), agora (M15, M5), fatos, níveis e cardápio de planos. Tudo por código, só com o passado."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from mneme import indicadores as ind
from mneme.desenho import desenhar
from mneme.leitura import atributos

from . import semantica as se
from .dados import DIAS, Dados

NOMES = {"4h": "H4", "1h": "H1", "15min": "M15", "5min": "M5"}
CUSTO = {"BTCUSDT": 14e-4, "ETHUSDT": 14e-4, "SOLUSDT": 16e-4}  # ida e volta: taxa, slippage e spread do registro
SEM = "sem direção"
RR_MINIMO, STOP_EM_CUSTOS, STOP_MAXIMO_H1, ALVO_MAXIMO_H1, ENTRADA_MAXIMA_H1 = 1.5, 3.0, 2.0, 3.0, 1.5
AGRESSAO_NEUTRA = 0.05


@dataclass
class Dossie:
    ativo: str
    momento: str
    preco: float
    atr_h1: float
    atr_m15: float
    texto: str
    ids: list[str]
    evidencias: dict[str, str]
    direcoes: dict[str, str]
    estados: dict[str, str]
    niveis: list[dict]
    planos: list[dict]
    fontes: dict[str, str]
    m5_fechou: int
    deteccoes: list[dict] = field(default_factory=list)
    glossario: dict[str, dict] = field(default_factory=dict)
    versao: int = 1


def _n(x: float, casas: int = 6) -> float:
    return float(f"{float(x):.{casas}g}")


def direcao_do_numero(x: float, neutro: float = AGRESSAO_NEUTRA) -> str:
    return SEM if not math.isfinite(x) or abs(x) < neutro else "alta" if x > 0 else "baixa"


def montar_planos(preco: float, atr_h1: float, atr_m15: float, niveis: list[dict], custo: float) -> list[dict]:
    """Até seis planos por lado. O stop nunca é menor que 3 custos, e o alvo paga 1,5 vez o risco depois do custo."""
    if not (atr_h1 > 0 and atr_m15 > 0):
        return []
    precos, planos, eps = sorted(n["preco"] for n in niveis), [], preco * 1e-9
    for lado, letra in ((1, "L"), (-1, "S")):
        o = precos if lado > 0 else [-p for p in reversed(precos)]  # na venda, o espelho
        p0, k = preco * lado, 0
        abaixo = [p for p in o if p0 - ENTRADA_MAXIMA_H1 * atr_h1 <= p < p0 - 0.1 * atr_m15]
        acima = [p for p in o if p0 + 0.1 * atr_m15 < p <= p0 + ENTRADA_MAXIMA_H1 * atr_h1]
        for tipo, e in [("recuo", p) for p in abaixo[-1:]] + [("mercado", p0)] + [("rompimento", p) for p in acima[:1]]:
            c = abs(e) * custo
            stops = [p - 0.1 * atr_m15 for p in o if STOP_EM_CUSTOS * c - eps <= e - p + 0.1 * atr_m15 <= STOP_MAXIMO_H1 * atr_h1 + eps][-2:]
            for stop in reversed(stops):
                risco = e - stop
                alvos = [p for p in o if c + RR_MINIMO * (risco + c) <= p - e <= ALVO_MAXIMO_H1 * atr_h1]
                if not alvos:
                    continue
                k += 1
                planos.append({"id": f"{letra}{k}", "lado": lado, "tipo": tipo, "entrada": _n(abs(e), 8), "stop": _n(abs(stop), 8), "alvo": _n(abs(alvos[0]), 8),
                               "rr": round((alvos[0] - e - c) / (risco + c), 2), "custo_r": round(c / risco, 2),
                               "obstaculos": sum(e + 0.1 * atr_m15 < p < alvos[0] for p in o)})
    return planos


def _ultimas(maior: pd.DataFrame, atr: float, quantas: int) -> str:
    """Cada vela como corpo e amplitude em ATR e volume contra a média de 20. Da mais antiga para a mais nova."""
    media = maior["volume"].rolling(20).mean()
    u = maior.iloc[-quantas:]
    return " | ".join(f"{i:%H:%M} corpo {(x.fechamento - x.abertura) / atr:+.1f} amp {(x.maxima - x.minima) / atr:.1f} vol {x.volume / media[i]:.1f}"
                      for i, x in zip(u.index, u.itertuples()))


def _agressao(velas: pd.DataFrame, minutos: int) -> float:
    u = velas.iloc[-minutos:]
    total = float(u["volume"].sum())
    return (2 * float(u["volume_comprador"].sum()) - total) / total if total else 0.0


def _variacao_oi(oi: pd.Series, janela: str) -> str:
    if oi.empty:
        return "sem dado"
    antes = oi[oi.index <= oi.index[-1] - pd.Timedelta(janela)]
    return f"{(oi.iloc[-1] / antes.iloc[-1] - 1) * 100:+.2f}%" if len(antes) else "sem dado"


def _conferir_velas(velas: pd.DataFrame, momento: pd.Timestamp) -> None:
    esperado = pd.date_range(momento - pd.Timedelta(days=DIAS), momento, freq="1min", inclusive="left")
    if len(velas) != len(esperado) or not velas.index.equals(esperado):
        raise ValueError(f"Histórico com minuto faltando ou repetido: {len(velas)} de {len(esperado)}.")


def montar(ativo: str, momento: pd.Timestamp, dados: Dados) -> Dossie:
    v = dados.velas
    _conferir_velas(v, momento)
    preco = float(v["fechamento"].iloc[-1])
    maiores = {t: ind.reamostrar(v, t) for t in NOMES}
    atr = {t: float(ind.atr(m, 14).iloc[-1]) for t, m in maiores.items()}
    tabela = {t: atributos(m) for t, m in maiores.items()}
    estados = {NOMES[t]: str(a["tendencia"].iloc[-1]) for t, a in tabela.items()}
    desenhos = {t: desenhar(v, ativo, t) for t in ("1h", "15min", "5min")}

    brutos = []
    for t, d in desenhos.items():
        nome = NOMES[t]
        tocado = lambda z: ", já tocado" if "FVG" in z["tipo"] and se.fvg_tocado(maiores[t], z["tipo"], z["preco"]) else ""
        brutos += [(n.preco, f"{n.tipo} {nome} ({n.toques} toques)") for n in d.niveis] + [(z["preco"], f"{z['tipo']} {nome}{tocado(z)}") for z in d.zonas]
        brutos += [(p, f"{k} {nome}") for k, p in d.referencias.items() if k != "VWAP" or t == "5min"]
    niveis: list[dict] = []
    for p, rotulo in sorted((p, r) for p, r in brutos if np.isfinite(p) and p > 0):
        if niveis and p - niveis[-1]["preco"] <= 0.15 * atr["15min"]:
            niveis[-1]["rotulos"].append(rotulo)
        elif abs(p - preco) <= 5 * atr["1h"]:
            niveis.append({"id": "", "preco": _n(p, 8), "rotulos": [rotulo]})
    for i, n in enumerate(niveis, 1):
        n["id"] = f"N{i}"
    planos = montar_planos(preco, atr["1h"], atr["15min"], niveis, CUSTO[ativo])

    agr = {m: _agressao(v, m) for m in (5, 15, 60)}
    taxa = f"{float(dados.funding.iloc[-1]) * 100:+.4f}% na última cobrança" if len(dados.funding) else "sem dado"
    andou = lambda m: f"{(preco / float(v['fechamento'].iloc[-1 - m]) - 1) * 100:+.2f}%"
    # linhas e Fibonacci entram em H1 e M15: em M5 mudam rápido demais, e H4 só dá o contexto
    do_tempo = lambda t: [x | {"tempo": NOMES[t]} for x in se.resumir(se.detectar(maiores[t], t, desenhos[t] if t in ("1h", "15min") else None, tabela[t]))]
    solta = lambda tecnica, texto, direcao=SEM: {"tecnica": tecnica, "detectou": texto, "direcao": direcao, "tempo": ""}
    contexto = do_tempo("4h") + do_tempo("1h") + [solta("funding", f"funding {taxa}"),
                                                   solta("open_interest", f"open interest {_variacao_oi(dados.oi, '1h')} e preço {andou(60)} em 1 hora")]
    agora = do_tempo("15min") + do_tempo("5min") + [
        solta("velas", "últimas 8 velas de M15, em ATR: " + _ultimas(maiores["15min"], atr["15min"], 8)),
        solta("velas", "últimas 12 velas de M5, em ATR: " + _ultimas(maiores["5min"], atr["5min"], 12)),
        solta("agressao", f"agressão, de -1 a 1: 5 min {agr[5]:+.2f}, 15 min {agr[15]:+.2f}, 60 min {agr[60]:+.2f}", direcao_do_numero(agr[15])),
        solta("open_interest", f"open interest {_variacao_oi(dados.oi, '15min')} e preço {andou(15)} em 15 minutos")]
    itens = [x | {"id": f"E{i}"} for i, x in enumerate(contexto + agora, 1)]
    linha = lambda x: f"{x['id']} [{x['direcao']}] {x['tempo'] + ': ' if x['tempo'] else ''}{x['detectou']}"
    glossario = se.glossario([x["tecnica"] for x in itens] + ["suporte_resistencia", "fvg", "order_block", "poc_vwap"])
    opostos = [f"{a} e {b}" for i, a in enumerate(estados) for b in list(estados)[i + 1:] if {estados[a], estados[b]} == {"alta", "baixa"}]
    lado_de = lambda lado: ", ".join(x["id"] for x in itens if x["direcao"] == lado) or "nenhum"
    n = len(contexto)
    linhas = [f"ativo: {ativo} perpétuo na Binance", f"momento (UTC): {momento:%Y-%m-%d %H:%M}", f"preço: {_n(preco, 8)}",
              f"amplitude média (ATR): H1 {_n(atr['1h'], 5)}, M15 {_n(atr['15min'], 5)}, M5 {_n(atr['5min'], 5)}", f"custo de ida e volta: {CUSTO[ativo] * 1e4:.0f} bps",
              "", "DETECÇÕES (entre colchetes, o sentido técnico)", "CONTEXTO (H4 e H1)", *map(linha, itens[:n]), "AGORA (M15 e M5)", *map(linha, itens[n:]),
              "", "GLOSSÁRIO (o que cada técnica significa)", *se.texto_do_glossario(glossario),
              "", "FATOS", "estado dos tempos: " + ", ".join(f"{k} {e}" for k, e in estados.items()), "tempos opostos: " + ("; ".join(opostos) or "nenhum"),
              f"sinais de alta: {lado_de('alta')}; sinais de baixa: {lado_de('baixa')}",
              "", "NÍVEIS (distância em ATR de M15)"]
    linhas += [f"{n['id']}: {n['preco']} ({(n['preco'] - preco) / atr['15min']:+.1f}) {'; '.join(n['rotulos'][:3])}" for n in niveis
               if abs(n["preco"] - preco) <= ALVO_MAXIMO_H1 * atr["1h"]]
    linhas += ["", "PLANOS"] + ([f"{p['id']}: {'Long' if p['lado'] > 0 else 'Short'} {p['tipo']}, entrada {p['entrada']}, stop {p['stop']}, alvo {p['alvo']}, "
                                 f"ganho sobre risco {p['rr']} já com custo, custo {p['custo_r']} R, níveis no caminho {p['obstaculos']}" for p in planos] or ["nenhum plano viável agora"])
    ult5 = maiores["5min"].iloc[-1]
    fontes = {"velas": v.index[-1].isoformat()} | ({"open_interest": dados.oi.index[-1].isoformat()} if len(dados.oi) else {}) | (
        {"funding": dados.funding.index[-1].isoformat()} if len(dados.funding) else {})
    return Dossie(ativo, momento.isoformat(), preco, atr["1h"], atr["15min"], "\n".join(linhas).replace("<", "(").replace(">", ")"), [x["id"] for x in itens],
                  {x["id"]: (x["tempo"] + ": " if x["tempo"] else "") + x["detectou"] for x in itens}, {x["id"]: x["direcao"] for x in itens}, estados, niveis, planos, fontes,
                  int(np.sign(ult5["fechamento"] - ult5["abertura"])), itens, glossario, 2)
