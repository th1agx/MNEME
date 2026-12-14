"""P2: movimento esperado contra custo na Binance, só no bloco de exploração (2025-03-01 a 2026-01-31).

Registro: estudos/e9/registro_p2_movimento_vs_custo.json (rascunho até a revisão do Codex). Este script segue o registro; mudanças
depois da revisão entram num adendo datado. Só lê CSVs públicos de data.binance.vision; nenhuma ordem, nenhuma chave.

    python estudos/e9/rodar_p2.py dados/binance_vision dados/e9/p2.json

Parte A: mapa descritivo da precisão exigida (p*) por ativo, prazo, regime de volatilidade, estrutura e cenário de custo.
Parte B: sinais já existentes, testados só no regime de volatilidade alta.
Simplificação declarada: em S1 e S2 o funding é somado pela janela inteira do prazo, mesmo quando a saída vem antes (limite superior).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rodar_p1 as p1  # noqa: E402  (reaproveita leitura, z de 7 dias e os quatro sinais do P1, com a proteção de período)

FIM = p1.FIM
TREINO_INI = pd.Timestamp("2024-12-01", tz="UTC")
E_INI = pd.Timestamp("2025-03-01", tz="UTC")
ATIVOS = p1.ATIVOS
HORIZONTES_A = (1, 5, 15, 60, 240, 1440)
HORIZONTES_B = (15, 60, 240)
JANELAS_PASSADO = (15, 60, 240, 1440, 10080)
PASSO_MIN = 5
SLIP_BPS = {"BTCUSDT": 1.0, "ETHUSDT": 1.0, "SOLUSDT": 2.0}  # hipótese, por lado, só em ordem a mercado
STOP_SLIP_BPS = 1.0
ESTRUTURAS = {"S1": (1.0, 1.0), "S2": (1.0, 2.0)}
FAMILIA_B = 6 * len(ATIVOS) * len(HORIZONTES_B) + 24  # 54 do P2 + 24 do P1
ALFA = 0.05
SORTEIOS_A = 2000
SORTEIOS_B = 200_000
LIMIAR = p1.LIMIAR
DIAS_PASSADO_REGIME = 30
PLACEBO_PASSOS = 3 * 288


def cenarios(ativo: str) -> dict[str, float]:
    """Custo por operação em bps, sem o funding (que entra no retorno de cada operação)."""
    s = SLIP_BPS[ativo]
    return {"futuros_taker": 10.0 + 2 * s, "futuros_maker": 4.0, "futuros_misto": 7.0 + s, "spot_taker": 20.0 + 2 * s, "spot_com_bnb": 15.0 + 2 * s}


# --- leitura -----------------------------------------------------------------------------------------------------------------

class Mercado:
    def __init__(self, v: pd.DataFrame):
        self.idx = v.index
        self.ns = v.index.as_unit("ns").asi8  # a unidade do índice varia com a versão do pandas: funding e janelas usam sempre ns
        self.open, self.high, self.low, self.close = (v[c].to_numpy(float) for c in ("abertura", "maxima", "minima", "fechamento"))
        self.vol, self.tb = v["volume"].to_numpy(float), v["tb"].to_numpy(float)
        self.frame = v


def ler_ohlc(pasta: Path) -> Mercado:
    """Velas de 1 min com máxima, mínima, volume e volume comprador. Mesma proteção de período do P1 (`_csvs` e corte em FIM)."""
    partes = []
    for arq in p1._csvs(pasta):
        d = pd.read_csv(arq, header=None, usecols=[0, 1, 2, 3, 4, 5, 9], names=["t", "abertura", "maxima", "minima", "fechamento", "volume", "tb"], dtype=str)
        partes.append(d[d["t"].str.isdigit()])
    v = pd.concat(partes)
    t = v["t"].astype("int64")
    v.index = pd.to_datetime(t, unit="us" if t.max() > 1e14 else "ms", utc=True)
    v = v.drop(columns="t").astype(float)
    v = v[~v.index.duplicated()].sort_index()
    v = v[v.index < FIM]
    return Mercado(v.reindex(pd.date_range(v.index[0], v.index[-1], freq="1min")))


def ler_funding(pasta: Path) -> tuple[np.ndarray, np.ndarray]:
    """Horas das liquidações de funding (ns) e a soma acumulada das taxas (decimal), com 0 na frente."""
    partes = [pd.read_csv(a) for a in p1._csvs(pasta)]
    f = pd.concat(partes)
    f.index = pd.to_datetime(f["calc_time"], unit="ms", utc=True)
    f = f[~f.index.duplicated()].sort_index()
    f = f[f.index < FIM]
    return f.index.as_unit("ns").asi8, np.concatenate([[0.0], np.cumsum(f["last_funding_rate"].astype(float).to_numpy())])


def funding_bps(tempos: np.ndarray, acumulado: np.ndarray, entrada_ns: np.ndarray, saida_ns: np.ndarray) -> np.ndarray:
    """Funding pago por quem está comprado entre a entrada (exclusive) e a saída (inclusive), em bps. Quem está vendido recebe o oposto."""
    a = np.searchsorted(tempos, entrada_ns, side="right")
    b = np.searchsorted(tempos, saida_ns, side="right")
    return (acumulado[b] - acumulado[a]) * 1e4


# --- volatilidade (só condição, nunca direção) ---------------------------------------------------------------------------------

def rv_passado(r2: pd.Series, w: int) -> pd.Series:
    return np.sqrt(r2.rolling(w, min_periods=max(1, int(0.8 * w))).sum())


def atributos_vol(m: Mercado, grade: pd.DatetimeIndex) -> tuple[pd.DataFrame, pd.Series]:
    """Atributos em t: só barras já fechadas (a barra aberta em t-1 min fecha em t). Devolve também r2 para o alvo."""
    r = np.log(pd.Series(m.close, index=m.idx)).diff()
    r2 = r * r
    cols = {f"rv{w}": np.log(np.maximum(rv_passado(r2, w).shift(1).reindex(grade), 1e-8)) for w in JANELAS_PASSADO}
    hora = (grade.hour + grade.minute / 60) / 24 * 2 * np.pi
    x = pd.DataFrame(cols, index=grade)
    x["sen"], x["cos"] = np.sin(hora), np.cos(hora)
    return x, r2


def alvo_vol(r2: pd.Series, grade: pd.DatetimeIndex, h: int) -> pd.Series:
    """log da vol realizada das barras abertas em t+1 ... t+h, que são as da operação."""
    fut = r2.rolling(h, min_periods=max(1, int(0.8 * h))).sum().shift(-(h - 1))
    return pd.Series(np.log(np.maximum(np.sqrt(fut.reindex(grade + pd.Timedelta(minutes=1)).to_numpy()), 1e-8)), index=grade)


def persistencia(r2: pd.Series, grade: pd.DatetimeIndex, h: int) -> pd.Series:
    return np.log(np.maximum(rv_passado(r2, max(h, 2)).shift(1).reindex(grade), 1e-8))


def vol_walk_forward(x: pd.DataFrame, y: pd.Series, grade: pd.DatetimeIndex, h: int, inicio_pred: pd.Timestamp, fim_pred: pd.Timestamp) -> tuple[pd.Series, pd.Series]:
    """Regressão linear (HAR com sazonalidade), reajustada no início de cada mês só com alvos já terminados (embargo de h min).
    Devolve a previsão do log da vol e sigma = exp(previsão + metade da variância dos resíduos do treino)."""
    xb = pd.Series(np.nan, index=grade)
    sigma = pd.Series(np.nan, index=grade)
    A = np.column_stack([np.ones(len(x)), x.to_numpy(float)])
    yv = y.to_numpy(float)
    bom = np.isfinite(A).all(1) & np.isfinite(yv)
    meses = pd.date_range(inicio_pred, fim_pred, freq="MS")
    for ini, fim in zip(meses[:-1], meses[1:]):
        treino = bom & (grade <= ini - pd.Timedelta(minutes=h))
        if treino.sum() < 2000:
            continue
        beta, *_ = np.linalg.lstsq(A[treino], yv[treino], rcond=None)
        s2 = float(np.var(yv[treino] - A[treino] @ beta))
        sel = (grade >= ini) & (grade < fim) & np.isfinite(A).all(1)
        xb[sel] = A[sel] @ beta
        sigma[sel] = np.exp(xb[sel] + 0.5 * s2)
    return xb, sigma


def regimes(sigma: pd.Series) -> pd.Series:
    """alta, media ou baixa: tercis de sigma contra os 30 dias anteriores (sem o ponto atual)."""
    passado = sigma.shift(1).rolling(DIAS_PASSADO_REGIME * 288, min_periods=5 * 288)
    q67, q33 = passado.quantile(2 / 3), passado.quantile(1 / 3)
    out = pd.Series(np.where(sigma >= q67, "alta", np.where(sigma <= q33, "baixa", "media")), index=sigma.index, dtype=object)
    out[sigma.isna() | q67.isna()] = None
    return out


def ganho_r2(y: pd.Series, xb: pd.Series, pers: pd.Series, dias: np.ndarray, rng: np.random.Generator) -> dict:
    """1 - SSE do modelo / SSE da persistência, só onde os dois existem. IC por bootstrap de dias inteiros."""
    ok = y.notna() & xb.notna() & pers.notna()
    if ok.sum() < 500:
        return {"n": int(ok.sum()), "ganho": None, "ic95": None, "regime_usado": False}
    e_m, e_p = ((y - xb)[ok] ** 2).to_numpy(), ((y - pers)[ok] ** 2).to_numpy()
    d = dias[ok.to_numpy()]
    u, inv = np.unique(d, return_inverse=True)
    sm, sp = np.bincount(inv, e_m), np.bincount(inv, e_p)
    sorteio = rng.integers(0, len(u), size=(2000, len(u)))
    g = 1 - sm[sorteio].sum(1) / sp[sorteio].sum(1)
    ic = [float(np.quantile(g, 0.025)), float(np.quantile(g, 0.975))]
    return {"n": int(ok.sum()), "ganho": float(1 - sm.sum() / sp.sum()), "ic95": ic, "regime_usado": bool(ic[0] > 0)}


# --- retornos das estruturas ---------------------------------------------------------------------------------------------------

def bruto_s0(m: Mercado, pos: np.ndarray, h: int, atraso: int = 0) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Compra em t+1+atraso (abertura) e saída no fechamento da barra aberta em t+h+atraso. Devolve L, S, e as barras de entrada e saída."""
    e, s = pos + 1 + atraso, pos + h + atraso
    ok = (pos >= 0) & (s < len(m.close))
    r = np.full(len(pos), np.nan)
    r[ok] = np.log(m.close[s[ok]] / m.open[e[ok]]) * 1e4
    return r, -r, e, s


def barreiras(m: Mercado, pos: np.ndarray, h: int, sigma: np.ndarray, k_stop: float, k_alvo: float, atraso: int = 0, bloco: int = 2_000_000) -> tuple[np.ndarray, np.ndarray]:
    """Stop de k_stop*sigma e alvo de k_alvo*sigma (em retorno logarítmico), tempo máximo h. Se os dois ficam na mesma vela, vale o stop.
    Devolve o retorno bruto em bps da compra e da venda, com 1 bp extra de slippage na saída de stop."""
    n = len(pos)
    L, S = np.full(n, np.nan), np.full(n, np.nan)
    janelas_alta = sliding_window_view(m.high, h)
    janelas_baixa = sliding_window_view(m.low, h)
    ini = pos + 1 + atraso
    valido = (pos >= 0) & (ini + h <= len(m.close)) & np.isfinite(sigma) & np.isfinite(m.open[np.minimum(ini, len(m.open) - 1)])
    quais = np.flatnonzero(valido)
    passo = max(1, bloco // h)
    for a in range(0, len(quais), passo):
        q = quais[a:a + passo]
        e = m.open[ini[q]][:, None]
        sg = sigma[q][:, None]
        alta, baixa = janelas_alta[ini[q]], janelas_baixa[ini[q]]
        fechamento_saida = m.close[ini[q] + h - 1]
        tempo = np.log(fechamento_saida / e[:, 0]) * 1e4
        for lado, (stop_hit, alvo_hit) in {"L": (baixa <= e * np.exp(-k_stop * sg), alta >= e * np.exp(k_alvo * sg)),
                                           "S": (alta >= e * np.exp(k_stop * sg), baixa <= e * np.exp(-k_alvo * sg))}.items():
            tem_s, tem_a = stop_hit.any(1), alvo_hit.any(1)
            i_s, i_a = stop_hit.argmax(1), alvo_hit.argmax(1)
            stop_primeiro = tem_s & (~tem_a | (i_s <= i_a))
            alvo_primeiro = tem_a & ~stop_primeiro
            saida = np.where(stop_primeiro, -k_stop * sg[:, 0] * 1e4 - STOP_SLIP_BPS, np.where(alvo_primeiro, k_alvo * sg[:, 0] * 1e4, tempo if lado == "L" else -tempo))
            (L if lado == "L" else S)[q] = saida
    return L, S


# --- parte A: precisão exigida -------------------------------------------------------------------------------------------------

def pstar(x: np.ndarray, c: float) -> float:
    """Precisão exigida de quem escolhe o lado: (c - E[X|X<=0]) / (E[X|X>0] - E[X|X<=0]). Fora de [0, 1] a conta não fecha."""
    x = x[np.isfinite(x)]
    cima, baixo = x[x > 0], x[x <= 0]
    if len(cima) == 0 or len(baixo) == 0:
        return float("nan")
    return float((c - baixo.mean()) / (cima.mean() - baixo.mean()))


def ic_pstar(x: np.ndarray, dia: np.ndarray, custos: dict[str, float], rng: np.random.Generator, sorteios: int = SORTEIOS_A) -> dict:
    ok = np.isfinite(x)
    x, dia = x[ok], dia[ok]
    u, inv = np.unique(dia, return_inverse=True)
    pos_ = x > 0
    su, nu = np.bincount(inv, np.where(pos_, x, 0.0)), np.bincount(inv, pos_.astype(float))
    sd, nd = np.bincount(inv, np.where(pos_, 0.0, x)), np.bincount(inv, (~pos_).astype(float))
    idx = rng.integers(0, len(u), size=(sorteios, len(u)))
    mu = su[idx].sum(1) / np.maximum(nu[idx].sum(1), 1)
    md = sd[idx].sum(1) / np.maximum(nd[idx].sum(1), 1)
    out = {}
    for nome, c in custos.items():
        p = (c - md) / (mu - md)
        out[nome] = {"p_estrela": pstar(x, c), "ic95": [float(np.nanquantile(p, 0.025)), float(np.nanquantile(p, 0.975))],
                     "densidade": float((x > c).mean())}
    return out


def resumo_x(x: np.ndarray) -> dict:
    x = x[np.isfinite(x)]
    if not len(x):
        return {"n": 0}
    return {"n": int(len(x)), "media": float(x.mean()), "mediana": float(np.median(x)), "q10": float(np.quantile(x, .1)), "q25": float(np.quantile(x, .25)),
            "q75": float(np.quantile(x, .75)), "q90": float(np.quantile(x, .9)),
            "e_cima": float(x[x > 0].mean()) if (x > 0).any() else None, "e_baixo": float(x[x <= 0].mean()) if (x <= 0).any() else None}


# --- parte B: sinais -----------------------------------------------------------------------------------------------------------

def sinal_fluxo(m: Mercado, grade: pd.DatetimeIndex) -> pd.Series:
    """Desequilíbrio de agressão em 15 min: (comprador - vendedor) / volume, z de 7 dias. z > 2 compra, z < -2 vende."""
    saldo = pd.Series(2 * m.tb - m.vol, index=m.idx).rolling(15, min_periods=12).sum()
    vol = pd.Series(m.vol, index=m.idx).rolling(15, min_periods=12).sum()
    z = p1.z_passado((saldo / vol).shift(1).reindex(grade))
    return pd.Series(np.where(z > LIMIAR, 1, np.where(z < -LIMIAR, -1, 0)), index=grade)


def selecionar(sinal: np.ndarray, h: int) -> np.ndarray:
    """Sem operações sobrepostas: depois de entrar, o próximo sinal espera a saída (entrada em t+1, última barra t+h)."""
    bloqueio = int(np.ceil((h + 1) / PASSO_MIN))
    livre, escolhidos = -1, []
    for i in np.flatnonzero(sinal):
        if i >= livre:
            escolhidos.append(i)
            livre = i + bloqueio
    return np.array(escolhidos, dtype=int)


def liquido_do_sinal(sinal: np.ndarray, h: int, L: np.ndarray, S: np.ndarray, custo: float, mascara: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Retorno líquido de cada operação escolhida e o índice delas. A máscara (regime) só filtra; nunca decide o lado."""
    s = np.where(mascara, sinal, 0) if mascara is not None else sinal
    idx = selecionar(s, h)
    d = sinal[idx]
    bruto = np.where(d > 0, L[idx], S[idx])
    ok = np.isfinite(bruto)
    return bruto[ok] - custo, idx[ok]


def limite_inferior(liq: np.ndarray, dia: np.ndarray, alfa: float, rng: np.random.Generator, sorteios: int = SORTEIOS_B, lote: int = 10_000) -> float:
    u, inv = np.unique(dia, return_inverse=True)
    s, c = np.bincount(inv, liq), np.bincount(inv).astype(float)
    medias = []
    for _ in range(max(1, sorteios // lote)):
        i = rng.integers(0, len(u), size=(lote, len(u)))
        medias.append(s[i].sum(1) / c[i].sum(1))
    return float(np.quantile(np.concatenate(medias), alfa / 2))


def blocos_tempo(liq: np.ndarray, quando: pd.DatetimeIndex) -> list[float | None]:
    cortes = pd.date_range(E_INI, FIM, periods=5)
    return [float(liq[(quando >= a) & (quando < b)].mean()) if ((quando >= a) & (quando < b)).any() else None for a, b in zip(cortes[:-1], cortes[1:])]


def candidata(n: int, minimo: int, inferior: float, blocos: list, atraso_liq: float | None, liquido: float, placebo_liq: float | None, regime_usado: bool) -> bool:
    positivos = sum(1 for b in blocos if b is not None and b > 0)
    return bool(regime_usado and n >= minimo and inferior > 0 and positivos >= 3 and atraso_liq is not None and atraso_liq > 0
                and placebo_liq is not None and liquido > placebo_liq)


# --- orquestração --------------------------------------------------------------------------------------------------------------

def processar_ativo(ativo: str, pasta: Path, rng: np.random.Generator) -> dict:
    m = ler_ohlc(pasta / "klines_1m" / ativo)
    tempos_f, acum_f = ler_funding(pasta / "fundingRate" / ativo)
    mt = p1.ler_metrics(pasta / "metrics" / ativo)
    imb = p1.ler_profundidade(pasta / "bookDepth" / ativo)
    grade = pd.date_range(TREINO_INI, FIM - pd.Timedelta(minutes=PASSO_MIN), freq=f"{PASSO_MIN}min")
    x, r2 = atributos_vol(m, grade)
    pos_todos = m.idx.get_indexer(grade)
    em_e = grade >= E_INI
    grade_e = grade[em_e]
    dia_e = grade_e.floor("D").asi8
    pos_e = pos_todos[em_e]
    sinais = p1.sinais(m.frame, mt, imb)
    sinais = {k: v.reindex(grade).fillna(0).to_numpy() for k, v in sinais.items()}
    sinais["FLUXO"] = sinal_fluxo(m, grade).to_numpy()
    nomes_b = {"POS1": "H-POS-1", "POS2": "H-POS-2", "OI": "H-OI-1", "LIVRO": "H-DEPTH-1", "FLUXO": "FLUXO", "PRECO": "base-OI"}
    custos = cenarios(ativo)
    saida = {"volatilidade": {}, "A": [], "B": []}
    regime_h, sigma_h = {}, {}
    for h in (5, 15, 60, 240, 1440):
        y = alvo_vol(r2, grade, h)
        xb, sg = vol_walk_forward(x, y, grade, h, E_INI, FIM)
        saida["volatilidade"][str(h)] = ganho_r2(y[em_e], xb[em_e], persistencia(r2, grade, h)[em_e], dia_e, rng)
        sigma_h[h], regime_h[h] = sg, regimes(sg)
    sigma_h[1] = sigma_h[5] / np.sqrt(5)
    regime_h[1] = regime_h[5]
    for h in HORIZONTES_A:
        sg = sigma_h[h][em_e].to_numpy()
        reg = regime_h[h][em_e].to_numpy()
        entrada = m.ns[np.minimum(pos_e + 1, len(m.ns) - 1)]
        L0, S0, _, s_bar = bruto_s0(m, pos_e, h)
        f = funding_bps(tempos_f, acum_f, entrada, m.ns[np.minimum(s_bar, len(m.ns) - 1)] + 60_000_000_000)
        estruturas = {"S0": (L0, S0)}
        for nome, (ks, ka) in ESTRUTURAS.items():
            estruturas[nome] = barreiras(m, pos_e, h, sg, ks, ka)
        for nome, (L, S) in estruturas.items():
            Xl, Xs = L - f, S + f  # futuros: compra paga o funding, venda recebe
            for regime in ("alta", "media", "baixa"):
                sel = reg == regime
                if sel.sum() < 200:
                    continue
                cel = {"ativo": ativo, "h": h, "estrutura": nome, "regime": regime, "n": int(sel.sum()), "bruto_compra": resumo_x(L[sel]),
                       "futuros_compra": ic_pstar(Xl[sel], dia_e[sel], {k: v for k, v in custos.items() if k.startswith("futuros")}, rng),
                       "futuros_venda": ic_pstar(Xs[sel], dia_e[sel], {k: v for k, v in custos.items() if k.startswith("futuros")}, rng),
                       "spot_compra": ic_pstar(L[sel], dia_e[sel], {k: v for k, v in custos.items() if k.startswith("spot")}, rng)}
                saida["A"].append(cel)
    # parte B
    for h in HORIZONTES_B:
        usado = saida["volatilidade"][str(h)]["regime_usado"]
        reg_g = regime_h[h].reindex(grade).to_numpy()
        alta_e = (reg_g[em_e] == "alta")
        entrada = m.ns[np.minimum(pos_e + 1, len(m.ns) - 1)]
        L0, S0, _, s_bar = bruto_s0(m, pos_e, h)
        f = funding_bps(tempos_f, acum_f, entrada, m.ns[np.minimum(s_bar, len(m.ns) - 1)] + 60_000_000_000)
        L1, S1, _, s_bar1 = bruto_s0(m, pos_e, h, atraso=1)
        f1 = funding_bps(tempos_f, acum_f, entrada + 60_000_000_000, m.ns[np.minimum(s_bar1, len(m.ns) - 1)] + 60_000_000_000)
        Ls1, Ss1 = barreiras(m, pos_e, h, sigma_h[h][em_e].to_numpy(), *ESTRUTURAS["S1"])
        c = custos["futuros_taker"]
        for rotulo, chave in nomes_b.items():
            sig = sinais[chave][em_e].astype(int)
            liq, idx = liquido_do_sinal(sig, h, L0 - f, S0 + f, c, alta_e)
            minimo = 100 if h == 240 else 200
            cel = {"sinal": rotulo, "ativo": ativo, "h": h, "regime_usado": usado, "n": int(len(liq))}
            if len(liq):
                quando = grade_e[idx]
                atraso, _ = liquido_do_sinal(sig, h, L1 - f1, S1 + f1, c, alta_e)
                placebo, _ = liquido_do_sinal(np.roll(sig, PLACEBO_PASSOS), h, L0 - f, S0 + f, c, alta_e)
                todos, _ = liquido_do_sinal(sig, h, L0 - f, S0 + f, c)
                baixa, _ = liquido_do_sinal(sig, h, L0 - f, S0 + f, c, reg_g[em_e] == "baixa")
                inferior = limite_inferior(liq, dia_e[idx], ALFA / FAMILIA_B, rng)
                bl = blocos_tempo(liq, quando)
                cel |= {"bruto_bps": float(liq.mean() + c), "liquido_bps": float(liq.mean()), "limite_inferior_bonferroni": inferior, "blocos_liquido_bps": bl,
                        "atraso_mais_1min_liquido_bps": float(atraso.mean()) if len(atraso) else None,
                        "placebo_liquido_bps": float(placebo.mean()) if len(placebo) else None,
                        "todos_os_regimes": {"n": int(len(todos)), "liquido_bps": float(todos.mean()) if len(todos) else None},
                        "regime_baixa": {"n": int(len(baixa)), "liquido_bps": float(baixa.mean()) if len(baixa) else None},
                        "espelho_liquido_bps": float(liquido_do_sinal(-sig, h, L0 - f, S0 + f, c, alta_e)[0].mean())}
                cel["candidata"] = candidata(len(liq), minimo, inferior, bl, cel["atraso_mais_1min_liquido_bps"], cel["liquido_bps"], cel["placebo_liquido_bps"], usado)
                # secundários, fora da família
                maker, _ = liquido_do_sinal(sig, h, L0 - f, S0 + f, custos["futuros_maker"], alta_e)
                comprado = np.where(sig > 0, sig, 0)
                spot, _ = liquido_do_sinal(comprado, h, L0, S0, custos["spot_taker"], alta_e)
                s1, _ = liquido_do_sinal(sig, h, Ls1, Ss1, c, alta_e)
                cel["secundarios"] = {k: ({"n": int(len(v)), "liquido_bps": float(v.mean())} if len(v) else {"n": 0}) for k, v in
                                      {"futuros_maker": maker, "spot_taker_comprado": spot, "estrutura_S1": s1}.items()}
            else:
                cel["candidata"] = False
            saida["B"].append(cel)
    return saida


def main(pasta: Path, destino: Path) -> None:
    rng = np.random.default_rng(20261214)
    resultado = {"registro": "estudos/e9/registro_p2_movimento_vs_custo.json", "avaliacao": [str(E_INI.date()), str((FIM - pd.Timedelta(days=1)).date())],
                 "familia_b": FAMILIA_B, "ativos": {}}
    for ativo in ATIVOS:
        resultado["ativos"][ativo] = processar_ativo(ativo, pasta, rng)
        print(ativo, "ok", flush=True)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
