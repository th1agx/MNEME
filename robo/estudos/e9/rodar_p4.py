"""P4: estratégias completas de tendência em 4 h e 1 d, futuros de BTC, ETH e SOL. Registro: estudos/e9/registro_p4_tendencia.json.

Revisão independente dispensada pelo dono em 14/12/2026 (ver adendo). Só lê CSVs já baixados no P3; nenhuma ordem, nenhuma chave.

    python estudos/e9/rodar_p4.py dados/binance_vision/carry dados/e9/p4.json

Retornos somados sobre capital constante (sem juros compostos).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rodar_p3 as p3  # noqa: E402  (leitura de funding e proteção de período: nada de 2026-02 em diante é aberto)

AVAL_INI = pd.Timestamp("2021-08-01", tz="UTC")
OOS_INI = pd.Timestamp("2025-01-01", tz="UTC")
FIM = p3.FIM
ATIVOS = p3.ATIVOS
TAXA = 5e-4
SLIP = {"BTCUSDT": 1e-4, "ETHUSDT": 1e-4, "SOLUSDT": 2e-4}
STOP_EXTRA = 5e-4
RISCO = 0.01
TFS = {"4h": 4, "1d": 24}
FAMILIAS = {
    "F1_momentum": {"4h": (30, 90, 180), "1d": (20, 60, 120)},
    "F2_rompimento": {"4h": (20, 55, 100), "1d": (20, 55, 100)},
    "F3_pullback": {"4h": ((10, 50), (20, 100), (50, 200)), "1d": ((10, 50), (20, 100), (50, 200))},
    "F4_rompimento_confirmado": {"4h": (20, 55, 100), "1d": (20, 55, 100)},
}
N_TESTES = len(FAMILIAS) * len(TFS)
ALFA = 0.05
PLACEBOS = 200
SORTEIOS = 20_000


# --- dados -------------------------------------------------------------------------------------------------------------------

def ler_horas(pasta: Path) -> pd.DataFrame:
    """Velas de 1 h do perpétuo com volume, numa grade sem buracos (hora ausente: sem negociação, preço repetido)."""
    partes = []
    for arq in p3._csvs(pasta):
        d = pd.read_csv(arq, header=None, usecols=[0, 1, 2, 3, 4, 5], names=["t", "abertura", "maxima", "minima", "fechamento", "volume"], dtype=str)
        partes.append(d[d["t"].str.isdigit()])
    d = pd.concat(partes)
    d.index = p3._tempo(d["t"])
    d = d.drop(columns="t").astype(float)
    d = d[~d.index.duplicated()].sort_index()
    d = d[d.index < FIM]
    g = d.reindex(pd.date_range(d.index[0], d.index[-1], freq="1h"))
    g["volume"] = g["volume"].fillna(0.0)
    g["fechamento"] = g["fechamento"].ffill()
    for c in ("abertura", "maxima", "minima"):
        g[c] = g[c].fillna(g["fechamento"])
    return g


def velas(h: pd.DataFrame, horas: int) -> pd.DataFrame:
    """Velas de 4 h ou 1 d (UTC), só completas. O índice é a hora de abertura; só se conhece a vela em índice + horas."""
    r = h.resample(f"{horas}h", origin="epoch")
    v = r.agg({"abertura": "first", "maxima": "max", "minima": "min", "fechamento": "last", "volume": "sum"})
    return v[r.size() == horas]


def atr(v: pd.DataFrame, n: int = 14) -> pd.Series:
    anterior = v["fechamento"].shift(1)
    tr = pd.concat([v["maxima"] - v["minima"], (v["maxima"] - anterior).abs(), (v["minima"] - anterior).abs()], axis=1).max(axis=1)
    return tr.rolling(n, min_periods=n).mean()


# --- sinais (tudo calculado com velas já fechadas) -----------------------------------------------------------------------------

def sinais(v: pd.DataFrame, familia: str, par) -> pd.DataFrame:
    """Colunas por vela: entra_c, entra_v, sai_c, sai_v (bool); stop_c, stop_v (preço do stop inicial); movel_c, movel_v (stop móvel candidato)."""
    c, a = v["fechamento"], atr(v)
    nunca = pd.Series(False, index=v.index)
    movel_c, movel_v = pd.Series(-np.inf, index=v.index), pd.Series(np.inf, index=v.index)
    if familia == "F1_momentum":
        s = np.sign(c - c.shift(par))
        mudou = (s != s.shift(1)) & s.shift(1).notna()
        entra_c, entra_v = mudou & (s > 0), mudou & (s < 0)
        sai_c, sai_v = entra_v, entra_c
        stop_c, stop_v = c - 3 * a, c + 3 * a
    elif familia in ("F2_rompimento", "F4_rompimento_confirmado"):
        alta = v["maxima"].shift(1).rolling(par, min_periods=par).max()
        baixa = v["minima"].shift(1).rolling(par, min_periods=par).min()
        entra_c, entra_v = c > alta, c < baixa
        if familia == "F4_rompimento_confirmado":
            forte = (v["volume"] > 1.5 * v["volume"].shift(1).rolling(20, min_periods=20).median()) & (a > a.shift(1).rolling(100, min_periods=100).median())
            entra_c, entra_v = entra_c & forte, entra_v & forte
        sai_c, sai_v = nunca, nunca
        stop_c, stop_v = c - 2 * a, c + 2 * a
        meio = par // 2
        movel_c = v["minima"].rolling(meio, min_periods=meio).min()
        movel_v = v["maxima"].rolling(meio, min_periods=meio).max()
    elif familia == "F3_pullback":
        rapida, lenta = par
        er = c.ewm(span=rapida, adjust=False, min_periods=rapida).mean()
        el = c.ewm(span=lenta, adjust=False, min_periods=lenta).mean()
        recuou_c = (c < er).astype(float).shift(1).rolling(5, min_periods=5).max() > 0
        recuou_v = (c > er).astype(float).shift(1).rolling(5, min_periods=5).max() > 0
        entra_c = (c > el) & (el > el.shift(1)) & recuou_c & (c > v["maxima"].shift(1))
        entra_v = (c < el) & (el < el.shift(1)) & recuou_v & (c < v["minima"].shift(1))
        sai_c, sai_v = nunca, nunca
        stop_c = v["minima"].rolling(5, min_periods=5).min() - 0.25 * a
        stop_v = v["maxima"].rolling(5, min_periods=5).max() + 0.25 * a
        movel_c, movel_v = c - 3 * a, c + 3 * a  # o stop só anda a favor, então vira "3 ATR do melhor fechamento"
    else:
        raise ValueError(familia)
    out = pd.DataFrame({"entra_c": entra_c, "entra_v": entra_v, "sai_c": sai_c, "sai_v": sai_v, "stop_c": stop_c, "stop_v": stop_v,
                        "movel_c": movel_c.fillna(-np.inf), "movel_v": movel_v.fillna(np.inf)}, index=v.index)
    pronto = a.notna()
    for col in ("entra_c", "entra_v", "sai_c", "sai_v"):
        out[col] = out[col] & pronto
    return out


def na_grade(s: pd.DataFrame, grade: pd.DatetimeIndex, horas: int) -> dict[str, np.ndarray]:
    """Leva cada vela para a hora em que ela já fechou (abertura da hora seguinte ao fim). Nas outras horas não há sinal."""
    s = s.copy()
    s.index = s.index + pd.Timedelta(hours=horas)
    s = s.reindex(grade)
    out = {c: s[c].fillna(False).to_numpy(bool) for c in ("entra_c", "entra_v", "sai_c", "sai_v")}
    out |= {c: s[c].to_numpy(float) for c in ("stop_c", "stop_v")}
    out["movel_c"] = s["movel_c"].fillna(-np.inf).to_numpy(float)
    out["movel_v"] = s["movel_v"].fillna(np.inf).to_numpy(float)
    return out


# --- execução ------------------------------------------------------------------------------------------------------------------

class Precos:
    def __init__(self, h: pd.DataFrame, funding: pd.Series, inicio: pd.Timestamp = AVAL_INI):
        self.idx = h.index
        self.o, self.h, self.l, self.c = (h[x].to_numpy(float) for x in ("abertura", "maxima", "minima", "fechamento"))
        self.funding = funding.reindex(h.index).fillna(0.0).to_numpy(float)
        self.primeira = int(h.index.searchsorted(inicio))
        self.dia = (h.index.floor("D").as_unit("ns").asi8 // 86_400_000_000_000).astype(np.int64)


def operar(p: Precos, s: dict[str, np.ndarray], slip: float, taxa: float = TAXA, atraso: int = 0) -> tuple[np.ndarray, list[tuple[int, int, int, float]]]:
    """Uma perna (ativo x parâmetro). Devolve o retorno líquido por hora, sobre o capital da perna, e as operações (entrada, saída, lado, retorno)."""
    n = len(p.o)
    pnl = np.zeros(n)
    ops: list[tuple[int, int, int, float]] = []
    entradas = np.flatnonzero((s["entra_c"] | s["entra_v"])[: n - atraso]) if n > atraso else np.array([], int)
    saidas = {1: np.flatnonzero(s["sai_c"]) + atraso, -1: np.flatnonzero(s["sai_v"]) + atraso}
    livre = p.primeira
    for d in entradas:
        e = d + atraso
        if e < livre or e >= n - 1:
            continue
        lado = 1 if s["entra_c"][d] else -1
        stop0 = s["stop_c" if lado > 0 else "stop_v"][d]
        entrada = p.o[e]
        if not np.isfinite(stop0) or lado * (entrada - stop0) <= 0:
            continue
        peso = min(1.0, RISCO / (lado * (entrada - stop0) / entrada))
        k = np.searchsorted(saidas[lado], e + 1)
        js = int(saidas[lado][k]) if k < len(saidas[lado]) and saidas[lado][k] < n else n  # saída por sinal
        fim = min(js, n - 1)
        # stop em cada hora de e..fim: inicial, e depois o móvel das velas fechadas após a entrada; só anda a favor
        movel = s["movel_c" if lado > 0 else "movel_v"][e : fim + 1].copy()
        movel[0] = stop0
        nivel = np.maximum.accumulate(movel) if lado > 0 else np.minimum.accumulate(movel)
        tocou = np.flatnonzero(p.l[e : fim + 1] <= nivel) if lado > 0 else np.flatnonzero(p.h[e : fim + 1] >= nivel)
        jt = e + int(tocou[0]) if len(tocou) else n
        if js <= jt and js < n:
            x, saida, extra, por_stop = js, p.o[js], 0.0, False
        elif jt < n:
            x, por_stop = jt, True
            alvo = nivel[jt - e]
            saida = min(alvo, p.o[jt]) if lado > 0 else max(alvo, p.o[jt])
            extra = STOP_EXTRA
        else:
            x, saida, extra, por_stop = n - 1, p.c[n - 1], 0.0, False
        h_pnl = np.zeros(x - e + 1)
        marcas = np.concatenate([[entrada], p.c[e:x], [saida]])
        h_pnl += lado * np.diff(marcas) / entrada
        h_pnl[0] -= taxa + slip
        h_pnl[-1] -= (taxa + slip + extra) * saida / entrada
        h_pnl[1:] -= lado * p.funding[e + 1 : x + 1] * p.o[e + 1 : x + 1] / entrada  # quem entrou na própria hora do funding não paga nem recebe
        pnl[e : x + 1] += peso * h_pnl
        ops.append((int(e), int(x), lado, float(peso * h_pnl.sum())))
        livre = x + 1 if por_stop else x  # saída por sinal permite inverter na mesma abertura
    return pnl, ops


def por_dia(pnl: np.ndarray, p: Precos) -> pd.Series:
    base = p.dia[0]
    soma = np.bincount(p.dia - base, pnl)
    s = pd.Series(soma, index=pd.date_range(p.idx[0].floor("D"), periods=len(soma), freq="D"))
    return s[(s.index >= AVAL_INI) & (s.index < FIM)]


def deslocar(s: dict[str, np.ndarray], passos: int, horas: int) -> dict[str, np.ndarray]:
    """Placebo: os sinais de entrada e saída giram no tempo; o stop inicial acompanha como distância relativa; o stop móvel fica."""
    out = dict(s)
    for c in ("entra_c", "entra_v", "sai_c", "sai_v"):
        out[c] = np.roll(s[c], passos)
    return out


def stops_do_placebo(s: dict[str, np.ndarray], referencia: np.ndarray, passos: int) -> dict[str, np.ndarray]:
    """O stop inicial do sinal deslocado mantém a distância relativa que tinha onde nasceu."""
    out = dict(s)
    for c in ("stop_c", "stop_v"):
        out[c] = np.roll(s[c] / referencia, passos) * referencia
    return out


# --- medidas ---------------------------------------------------------------------------------------------------------------------

def ic_blocos(x: np.ndarray, rng: np.random.Generator, alfa: float, bloco: int = 20, sorteios: int = SORTEIOS) -> list[float]:
    """Intervalo da média diária por bootstrap circular em blocos, anualizado."""
    n = len(x)
    k = int(np.ceil(n / bloco))
    soma = np.concatenate([[0.0], np.cumsum(np.concatenate([x, x[:bloco]]))])
    blocos_ = soma[bloco : bloco + n] - soma[:n]
    medias = blocos_[rng.integers(0, n, size=(sorteios, k))].sum(1) / (k * bloco)
    return [float(np.quantile(medias, alfa / 2) * 365), float(np.quantile(medias, 1 - alfa / 2) * 365)]


def resumo(r: pd.Series) -> dict:
    if not len(r):
        return {"dias": 0}
    ac = r.cumsum()
    dp = float(r.std())
    return {"dias": int(len(r)), "total": float(r.sum()), "ao_ano": float(r.mean() * 365), "sharpe": float(r.mean() / dp * np.sqrt(365)) if dp > 0 else 0.0,
            "maior_queda": float((ac.cummax().clip(lower=0) - ac).max())}


def periodos(r: pd.Series) -> dict[str, float]:
    ano = np.minimum(r.index.year, 2025)  # 2025 inclui janeiro de 2026
    return {str(int(a)): float(r[ano == a].sum()) for a in sorted(set(ano))}


def veredito(m: dict) -> str:
    """Critérios do registro, na ordem."""
    estavel = (m["oos_total"] > 0 and m["ativos_positivos"] >= 2 and m["periodos_positivos"] >= 3 and m["parametros_positivos"] >= 2
               and m["custo_2x_total"] > 0 and m["atraso_total"] > 0)
    if estavel and m["ic_dev"][0] > 0 and m["percentil_placebo"] > 95 and m["operacoes"] >= 100:
        return "candidata"
    if estavel and m["sharpe"] >= 0.7:
        return "inconclusiva_promissora"
    return "sem_vantagem_medida"


def avaliar(precos: dict[str, Precos], horas_por_ativo: dict[str, pd.DataFrame], familia: str, tf: str, rng: np.random.Generator, placebos: int = PLACEBOS) -> dict:
    horas = TFS[tf]
    pernas, sinais_perna = {}, {}
    ops_todas = []
    for ativo, p in precos.items():
        v = velas(horas_por_ativo[ativo], horas)
        for par in FAMILIAS[familia][tf]:
            s = na_grade(sinais(v, familia, par), p.idx, horas)
            sinais_perna[(ativo, str(par))] = s
            pnl, ops = operar(p, s, SLIP[ativo])
            pernas[(ativo, str(par))] = por_dia(pnl, p)
            ops_todas += [(ativo, p.idx[e], lado, r) for e, _, lado, r in ops]
    tab = pd.DataFrame(pernas).fillna(0.0)
    carteira = tab.mean(axis=1)

    def variante(taxa=TAXA, mult=1.0, atraso=0) -> pd.Series:
        t = {k: por_dia(operar(precos[k[0]], s, SLIP[k[0]] * mult, taxa, atraso)[0], precos[k[0]]) for k, s in sinais_perna.items()}
        return pd.DataFrame(t).fillna(0.0).mean(axis=1)

    nulos = []
    dias_total = len(carteira)
    for _ in range(placebos):
        passos = int(rng.integers(30, max(31, dias_total - 30))) * 24
        t = {}
        for k, s in sinais_perna.items():
            p = precos[k[0]]
            g = stops_do_placebo(deslocar(s, passos, horas), p.o, passos)
            t[k] = por_dia(operar(p, g, SLIP[k[0]])[0], p)
        nulos.append(float(pd.DataFrame(t).fillna(0.0).mean(axis=1).sum()))

    mercado = pd.DataFrame({a: por_dia(np.concatenate([[0.0], np.diff(p.c) / p.c[:-1]]), p) for a, p in precos.items()}).mean(axis=1).reindex(carteira.index).fillna(0.0)
    beta = float(np.cov(carteira, mercado)[0, 1] / mercado.var()) if mercado.var() > 0 else 0.0
    btc = horas_por_ativo[ATIVOS[0]]["fechamento"].resample("D").last() if ATIVOS[0] in horas_por_ativo else None
    regime = {}
    if btc is not None:
        acima = (btc > btc.rolling(200, min_periods=200).mean()).shift(1, fill_value=False).reindex(carteira.index, fill_value=False)
        regime = {"btc_acima_da_media_200d": resumo(carteira[acima.to_numpy(bool)]), "btc_abaixo": resumo(carteira[~acima.to_numpy(bool)])}

    dev, oos = carteira[carteira.index < OOS_INI], carteira[carteira.index >= OOS_INI]
    ativos_ = {a: float(tab[[k for k in tab.columns if k[0] == a]].mean(axis=1).sum()) for a in precos}
    params = {str(par): float(tab[[k for k in tab.columns if k[1] == str(par)]].mean(axis=1).sum()) for par in FAMILIAS[familia][tf]}
    peso = 1.0 / len(pernas)
    m = {
        "familia": familia, "tf": tf, "operacoes": len(ops_todas), "tudo": resumo(carteira), "desenvolvimento": resumo(dev), "fora_da_amostra": resumo(oos),
        "ic_dev": ic_blocos(dev.to_numpy(), rng, ALFA / N_TESTES), "por_ativo": ativos_, "por_parametro": params, "por_periodo": periodos(carteira),
        "por_lado": {nome: {"n": sum(1 for o in ops_todas if o[2] == l), "total": float(peso * sum(o[3] for o in ops_todas if o[2] == l))} for nome, l in (("compra", 1), ("venda", -1))},
        "acerto": float(np.mean([o[3] > 0 for o in ops_todas])) if ops_todas else None,
        "ganho_medio_sobre_perda_media": (float(np.mean([o[3] for o in ops_todas if o[3] > 0]) / -np.mean([o[3] for o in ops_todas if o[3] <= 0]))
                                          if any(o[3] > 0 for o in ops_todas) and any(o[3] <= 0 for o in ops_todas) else None),
        "regime": regime, "beta_mercado": beta, "alfa_ao_ano": float((carteira - beta * mercado).mean() * 365),
        "comprar_e_segurar": resumo(mercado),
        "placebo": {"n": len(nulos), "mediana": float(np.median(nulos)) if nulos else None, "p95": float(np.quantile(nulos, 0.95)) if nulos else None},
    }
    m["percentil_placebo"] = float(100 * np.mean(np.array(nulos) < carteira.sum())) if nulos else 0.0
    m["custo_2x_total"] = float(variante(taxa=2 * TAXA, mult=2.0).sum())
    m["atraso_total"] = float(variante(atraso=1).sum())
    m |= {"oos_total": float(oos.sum()), "sharpe": m["tudo"]["sharpe"], "ativos_positivos": sum(v > 0 for v in ativos_.values()),
          "periodos_positivos": sum(v > 0 for v in m["por_periodo"].values()), "parametros_positivos": sum(v > 0 for v in params.values())}
    m["veredito"] = veredito(m)
    m["_carteira"] = carteira
    return m


def main(raiz: Path, destino: Path) -> None:
    rng = np.random.default_rng(20261214)
    horas = {a: ler_horas(raiz / "perp" / a) for a in ATIVOS}
    precos = {a: Precos(horas[a], p3.ler_funding(raiz / "funding" / a)) for a in ATIVOS}
    res = {}
    for familia in FAMILIAS:
        for tf in TFS:
            res[f"{familia}|{tf}"] = avaliar(precos, horas, familia, tf, rng)
            print(familia, tf, "ok", flush=True)
    ganho_confirmacao = {}
    for tf in TFS:
        dif = res[f"F4_rompimento_confirmado|{tf}"]["_carteira"] - res[f"F2_rompimento|{tf}"]["_carteira"]
        ganho_confirmacao[tf] = {"total": float(dif.sum()), "ic95_ao_ano": ic_blocos(dif.to_numpy(), rng, 0.05)}
    for m in res.values():
        m.pop("_carteira")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps({"registro": "estudos/e9/registro_p4_tendencia.json", "n_testes": N_TESTES, "resultados": res,
                                   "confirmacao_de_volume_e_volatilidade": ganho_confirmacao}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
