"""P6: carteira de tendência (E1a, E1b) e momentum entre moedas (E2), e a mistura (E3), em perpétuos USDT-M. Registro: registro_p6_carteira.json.

Só lê CSVs públicos baixados por baixar_p6.py; nenhuma ordem, nenhuma chave. Nada de 2026-02-01 em diante é aberto.

    uv run python estudos/e9/rodar_p6.py universo   # lista as moedas que entram no universo (para baixar o funding)
    uv run python estudos/e9/rodar_p6.py medir      # dados/e9/p6.json

Retornos somados sobre capital constante (sem juros compostos), como no P4.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from rodar_p4 import ic_blocos, resumo  # noqa: E402

from mneme.laboratorio.registro import Registro, impressao_dos_dados  # noqa: E402
from mneme.laboratorio.validacao import sharpe_deflacionado  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
DADOS = RAIZ / "dados" / "binance_vision" / "p6"
FIM = pd.Timestamp("2026-02-01", tz="UTC")
AVAL_INI = pd.Timestamp("2021-08-01", tz="UTC")
OOS_INI = pd.Timestamp("2025-01-01", tz="UTC")
JANELAS = (5, 10, 20, 30, 60, 90, 150, 250, 360)
LOOKBACKS = (14, 28, 56)
TAMANHO, MINIMO_DIAS, POR_LADO = 20, 90, 4
VOL_ALVO, VOL_DIAS = 0.25, 60
TAXA = 5e-4
SLIP_GRANDES, SLIP_OUTRAS = 1e-4, 5e-4
N_TESTES = 4
ALFA = 0.05 / N_TESTES
PLACEBOS = 200
SHARPES_P4 = (1.029, 0.687, 0.893, 0.635, 0.846, 0.528, 1.060, 0.563)  # anuais, carteira inteira de cada teste do P4


# --- leitura -----------------------------------------------------------------------------------------------------------------

def ler_velas(pasta: Path = DADOS / "klines_1d") -> dict[str, pd.DataFrame]:
    """Painel diário: fechamento, máxima, mínima e volume em USDT, uma coluna por moeda. Corta tudo de FIM em diante."""
    cols = {}
    for arq in sorted(pasta.glob("*.csv")):
        if arq.stat().st_size < 10:
            continue
        d = pd.read_csv(arq, header=None, usecols=[0, 2, 3, 4, 7], names=["t", "maxima", "minima", "fechamento", "volume"])
        d.index = pd.to_datetime(d.pop("t"), unit="ms", utc=True).dt.floor("D")
        d = d[~d.index.duplicated()].sort_index()
        cols[arq.stem] = d[d.index < FIM]
    return {c: pd.DataFrame({s: d[c] for s, d in cols.items()}).sort_index() for c in ("fechamento", "maxima", "minima", "volume")}


def ler_funding(simbolos: list[str], indice: pd.DatetimeIndex, pasta: Path = DADOS / "funding") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Funding somado por dia de posição: liquidações em (00:00 do dia, 00:00 do dia seguinte]. Também devolve onde há arquivo."""
    soma = pd.DataFrame(0.0, indice, simbolos)
    coberto = pd.DataFrame(False, indice, simbolos)
    for s in simbolos:
        arq = pasta / f"{s}.csv"
        if not arq.exists() or arq.stat().st_size < 10:
            continue
        f = pd.read_csv(arq, header=None, usecols=[0, 2], names=["t", "taxa"])
        dia = (pd.to_datetime(f["t"], unit="ms", utc=True) - pd.Timedelta(milliseconds=1)).dt.floor("D")
        por_dia = f["taxa"].groupby(dia).sum()
        por_dia = por_dia[por_dia.index.isin(indice)]
        soma.loc[por_dia.index, s] = por_dia.values
        meses = set(dia.dt.strftime("%Y-%m"))
        coberto[s] = indice.strftime("%Y-%m").isin(meses)
    return soma, coberto


# --- universo e sinais -------------------------------------------------------------------------------------------------------

def universo(volume: pd.DataFrame, fechamento: pd.DataFrame, tamanho: int = TAMANHO, minimo_dias: int = MINIMO_DIAS) -> pd.DataFrame:
    """No 1º dia de cada mês, as `tamanho` moedas de maior volume nos 30 dias anteriores, com `minimo_dias` de histórico antes."""
    idx = fechamento.index
    membro = pd.DataFrame(False, idx, fechamento.columns)
    historico = fechamento.notna().cumsum()
    for inicio in pd.date_range(idx[0].normalize() + pd.offsets.MonthBegin(1), idx[-1], freq="MS"):
        antes = idx[idx < inicio]
        if not len(antes):
            continue
        ok = historico.loc[antes[-1]] >= minimo_dias
        vol30 = volume.loc[inicio - pd.Timedelta(days=30): antes[-1]].sum()[ok]
        escolhidas = vol30[vol30 > 0].sort_values(ascending=False, kind="stable").index[:tamanho]
        mes = (idx >= inicio) & (idx < inicio + pd.offsets.MonthBegin(1))
        membro.loc[mes, escolhidas] = True
    return membro


def donchian(fech: np.ndarray, maxima: np.ndarray, minima: np.ndarray, n: int) -> np.ndarray:
    """Comprado (1) depois que o fechamento passa a máxima das n velas anteriores; sai abaixo do stop móvel (meio do canal, só sobe)."""
    estado = np.zeros(len(fech))
    dentro, stop = False, 0.0
    for t in range(n, len(fech)):
        janela_max, janela_min = maxima[t - n:t], minima[t - n:t]
        if np.isnan(fech[t]) or np.isnan(janela_max).any() or np.isnan(janela_min).any():
            dentro = False
            continue
        meio = (janela_max.max() + janela_min.min()) / 2
        if dentro:
            stop = max(stop, meio)
            dentro = fech[t] >= stop
        elif fech[t] > janela_max.max():
            dentro, stop = True, meio
        estado[t] = float(dentro)
    return estado


def sinais_tendencia(p: dict[str, pd.DataFrame], colunas: list[str]) -> dict[int, pd.DataFrame]:
    f, h, l = (p[k][colunas].to_numpy(float) for k in ("fechamento", "maxima", "minima"))
    return {n: pd.DataFrame(np.column_stack([donchian(f[:, j], h[:, j], l[:, j], n) for j in range(len(colunas))]) if colunas else
                            np.zeros((len(f), 0)), p["fechamento"].index, colunas) for n in JANELAS}


def volatilidade(fech: pd.DataFrame) -> pd.Series:
    r = fech / fech.shift(1) - 1
    return r.rolling(VOL_DIAS, min_periods=VOL_DIAS).std() * np.sqrt(365)


def pesos_tendencia(sinal: pd.DataFrame, vol: pd.DataFrame, membro: pd.DataFrame, tamanho: int) -> pd.DataFrame:
    w = (sinal * (VOL_ALVO / vol).clip(upper=2.0) / tamanho).where(membro, 0.0).fillna(0.0)
    bruto = w.abs().sum(axis=1)
    return w.div(bruto.clip(lower=1.0), axis=0)


def pesos_btc(sinal: pd.Series, vol: pd.Series) -> pd.Series:
    return (sinal * (VOL_ALVO / vol).clip(upper=1.0)).fillna(0.0)


def pesos_momentum(fech: pd.DataFrame, membro: pd.DataFrame, janela: int, por_lado: int = POR_LADO,
                   rng: np.random.Generator | None = None) -> pd.DataFrame:
    """Toda segunda: compra as `por_lado` de maior retorno em `janela` dias e vende as de menor, 0,5x por lado; segura 7 dias.
    Com `rng`, a ordem é sorteada (placebo), nas mesmas datas e com o mesmo número de moedas."""
    ret = fech / fech.shift(janela) - 1
    w = pd.DataFrame(np.nan, fech.index, fech.columns)
    for t in fech.index[fech.index.day_of_week == 0]:
        r = ret.loc[t][membro.loc[t] & fech.loc[t].notna()].dropna()
        linha = pd.Series(0.0, fech.columns)
        if len(r) >= 2 * por_lado:
            ordem = r.sort_values(kind="stable").index if rng is None else r.index[rng.permutation(len(r))]
            linha[ordem[-por_lado:]] = 0.5 / por_lado
            linha[ordem[:por_lado]] = -0.5 / por_lado
        w.loc[t] = linha
    return w.ffill().fillna(0.0)


def estrategias(p: dict[str, pd.DataFrame], tamanho: int = TAMANHO, minimo_dias: int = MINIMO_DIAS, deslocar: int = 0,
                rng: np.random.Generator | None = None, membro: pd.DataFrame | None = None, sinais: dict | None = None) -> dict:
    """Pesos diários de cada estratégia. `deslocar` (placebo de tendência) gira os sinais no tempo; `rng` sorteia o momentum."""
    fech = p["fechamento"]
    membro = universo(p["volume"], fech, tamanho, minimo_dias) if membro is None else membro
    colunas = list(fech.columns[membro.any()].union(["BTCUSDT"]).intersection(fech.columns))
    sinais = sinais_tendencia(p, colunas) if sinais is None else sinais
    girar = (lambda s: pd.DataFrame(np.roll(s.to_numpy(), deslocar, 0), s.index, s.columns)) if deslocar else (lambda s: s)
    vol = volatilidade(fech[colunas])
    zero = pd.DataFrame(0.0, fech.index, fech.columns)
    ha_preco = fech.notna()

    def completa(w: pd.DataFrame) -> pd.DataFrame:
        return w.reindex(columns=fech.columns, fill_value=0.0).where(ha_preco, 0.0)

    por_n = {n: completa(pesos_tendencia(girar(s), vol, membro[colunas], tamanho)) for n, s in sinais.items()}
    media = girar(sum(sinais.values()) / len(sinais))
    e1b = completa(pesos_tendencia(media, vol, membro[colunas], tamanho))
    e1a = zero.copy()
    if "BTCUSDT" in colunas:
        e1a["BTCUSDT"] = pesos_btc(media["BTCUSDT"], vol["BTCUSDT"])
        e1a = e1a.where(ha_preco, 0.0)
    por_l = {L: completa(pesos_momentum(fech, membro, L, rng=rng)) for L in LOOKBACKS}
    e2 = sum(por_l.values()) / len(por_l)
    return {"E1a": e1a, "E1b": e1b, "E2": e2, "E3": 0.5 * e1b + 0.5 * e2, "membro": membro,
            "por_parametro": {**{f"N{n}": w for n, w in por_n.items()}, **{f"L{L}": w for L, w in por_l.items()}}}


# --- resultado ---------------------------------------------------------------------------------------------------------------

def atrasar(w: pd.DataFrame, dias: int) -> pd.DataFrame:
    return w.shift(dias).fillna(0.0)


def resultado(w: pd.DataFrame, fech: pd.DataFrame, funding: pd.DataFrame, custo: float = 1.0) -> pd.DataFrame:
    """Peso decidido no fechamento de t rende de t a t+1; a troca de peso em t paga taxa e slippage; o funding de t+1 segue o lado."""
    r = (fech / fech.shift(1) - 1).fillna(0.0)
    lado = pd.Series(SLIP_OUTRAS, w.columns)
    lado[lado.index.isin(["BTCUSDT", "ETHUSDT"])] = SLIP_GRANDES
    troca = (w - w.shift(1).fillna(0.0)).abs()
    custo_t = (troca * (TAXA + lado) * custo).sum(axis=1)
    anterior = w.shift(1).fillna(0.0)
    bruto = (anterior * r).sum(axis=1)
    fund = -(anterior * funding.reindex_like(w).fillna(0.0)).sum(axis=1)
    pago = custo_t.shift(1).fillna(0.0)
    return pd.DataFrame({"bruto": bruto, "custo": -pago, "funding": fund, "liquido": bruto - pago + fund, "giro": troca.sum(axis=1)})


def veredito(m: dict) -> str:
    """Critérios do registro, na ordem."""
    estavel = (m["oos_total"] > 0 and m["periodos_positivos"] >= 3 and m["parametros_ok"] and m["custo_2x_total"] > 0
               and m["atraso_total"] > 0 and m["beta_ok"])
    if estavel and m["ic_dev"][0] > 0 and m["percentil_placebo"] > 95:
        return "candidata"
    if estavel and m["sharpe"] >= 0.7:
        return "inconclusiva_promissora"
    return "sem_vantagem_medida"


def _periodos(r: pd.Series) -> dict[str, float]:
    ano = np.minimum(r.index.year, 2025)
    return {("2021-08/12" if a == 2021 else "2025-01/2026-01" if a == 2025 else str(a)): float(r[ano == a].sum()) for a in sorted(set(ano))}


def _aval(s: pd.Series) -> pd.Series:
    return s[(s.index >= AVAL_INI) & (s.index < FIM)]


def avaliar(nome: str, pesos: dict, p: dict, funding: pd.DataFrame, placebo: list[float], rng: np.random.Generator) -> dict:
    fech = p["fechamento"]
    w = pesos[nome]
    base = resultado(w, fech, funding)
    liq = _aval(base["liquido"])
    dev, oos = liq[liq.index < OOS_INI], liq[liq.index >= OOS_INI]
    btc = _aval((fech["BTCUSDT"] / fech["BTCUSDT"].shift(1) - 1).fillna(0.0))
    beta = float(np.cov(liq, btc)[0, 1] / btc.var())
    alfa = float((liq - beta * btc).mean() * 365)
    sma = fech["BTCUSDT"].rolling(200, min_periods=200).mean()
    acima = _aval((fech["BTCUSDT"] > sma).shift(1).fillna(False).astype(bool))
    if nome in ("E1a", "E1b"):
        chaves = [f"N{n}" for n in JANELAS]
    elif nome == "E2":
        chaves = [f"L{L}" for L in LOOKBACKS]
    else:
        chaves = []
    params = {k: float(_aval(resultado(pesos["por_parametro"][k] if nome != "E1a" else _so_btc(pesos["por_parametro"][k], fech), fech,
                                       funding)["liquido"]).sum()) for k in chaves}
    if nome == "E3":
        params = {"metade_E1b": float(_aval(resultado(0.5 * pesos["E1b"], fech, funding)["liquido"]).sum()),
                  "metade_E2": float(_aval(resultado(0.5 * pesos["E2"], fech, funding)["liquido"]).sum())}
        parametros_ok = all(v > 0 for v in params.values())
    else:
        parametros_ok = sum(v > 0 for v in params.values()) >= int(np.ceil(2 * len(params) / 3))
    m = {
        "tudo": resumo(liq), "desenvolvimento": resumo(dev), "fora_da_amostra": resumo(oos),
        "ic_dev": ic_blocos(dev.to_numpy(), rng, ALFA), "por_periodo": _periodos(liq), "por_parametro": params,
        "regime": {"btc_acima_da_media_200d": float(liq[acima].sum()), "btc_abaixo": float(liq[~acima].sum())},
        "beta_btc": beta, "alfa_ao_ano": alfa,
        "custos": {"taxa_e_slippage": float(_aval(base["custo"]).sum()), "funding": float(_aval(base["funding"]).sum()),
                   "bruto": float(_aval(base["bruto"]).sum()), "giro_ao_ano": float(_aval(base["giro"]).sum() / (len(liq) / 365))},
        "exposicao_bruta_media": float(_aval(w.abs().sum(axis=1)).mean()),
        "placebo": {"n": len(placebo), "mediana": float(np.median(placebo)), "p95": float(np.quantile(placebo, 0.95))},
    }
    if nome == "E2":
        m["por_lado"] = {lado: float(_aval(resultado(w.clip(**lim), fech, funding)["liquido"]).sum())
                         for lado, lim in (("compra", {"lower": 0}), ("venda", {"upper": 0}))}
    bh = resumo(btc)
    m["percentil_placebo"] = float(100 * np.mean(np.array(placebo) < liq.sum()))
    m["custo_2x_total"] = float(_aval(resultado(w, fech, funding, custo=2.0)["liquido"]).sum())
    m["atraso_total"] = float(_aval(resultado(atrasar(w, 1), fech, funding)["liquido"]).sum())
    m["oos_total"] = float(oos.sum())
    m["sharpe"] = m["tudo"]["sharpe"]
    m["periodos_positivos"] = sum(v > 0 for v in m["por_periodo"].values())
    m["parametros_ok"] = parametros_ok
    m["beta_ok"] = (alfa > 0 and m["tudo"]["maior_queda"] < bh["maior_queda"]) if nome in ("E1a", "E1b") else True
    m["veredito"] = veredito(m)
    m["_liquido"] = liq
    return m


def _so_btc(w: pd.DataFrame, fech: pd.DataFrame) -> pd.DataFrame:
    """E1a por janela: a mesma janela, só no BTC, com o alvo de volatilidade do E1a."""
    sinal = (w["BTCUSDT"] > 0).astype(float)
    saida = pd.DataFrame(0.0, w.index, w.columns)
    saida["BTCUSDT"] = pesos_btc(sinal, volatilidade(fech[["BTCUSDT"]])["BTCUSDT"]).where(fech["BTCUSDT"].notna(), 0.0)
    return saida


def referencias(p: dict, membro: pd.DataFrame, e1a: pd.Series) -> dict:
    """Sem custos. BTC comprado; BTC na volatilidade do E1a; cesta igual das moedas do universo (peso constante no mês)."""
    fech = p["fechamento"]
    r = (fech / fech.shift(1) - 1).fillna(0.0)
    btc = _aval(r["BTCUSDT"])
    escala = e1a.std() / btc.std()
    cesta = _aval((membro.shift(1, fill_value=False) * r).sum(axis=1) / membro.shift(1, fill_value=False).sum(axis=1).clip(lower=1))
    return {"comprar_e_segurar_btc": resumo(btc), "btc_mesma_volatilidade": resumo(btc * escala), "cesta_igual_universo": resumo(cesta)}


# --- execução ----------------------------------------------------------------------------------------------------------------

def _universo_listado(p: dict) -> list[str]:
    membro = universo(p["volume"], p["fechamento"])
    return sorted(membro.columns[membro.any()].union(["BTCUSDT"]))


def main(modo: str) -> None:
    p = ler_velas()
    if modo == "universo":
        print(" ".join(_universo_listado(p)))
        return
    rng = np.random.default_rng(20261222)
    pesos = estrategias(p)
    membro = pesos["membro"]
    simbolos = list(p["fechamento"].columns)
    funding, coberto = ler_funding(_universo_listado(p), p["fechamento"].index)
    funding = funding.reindex(columns=simbolos, fill_value=0.0)
    ativos = sum(pesos[k].abs() > 0 for k in ("E1b", "E2"))
    sem_funding = int(_aval(((ativos > 0) & ~coberto.reindex(columns=simbolos, fill_value=False)).sum(axis=1)).sum())
    colunas = list(p["fechamento"].columns[membro.any()].union(["BTCUSDT"]))
    sinais = sinais_tendencia(p, colunas)
    nulos = {k: [] for k in ("E1a", "E1b", "E2", "E3")}
    n = len(p["fechamento"])
    for i in range(PLACEBOS):
        desl = int(rng.integers(30, n - 30))
        pl = estrategias(p, deslocar=desl, rng=rng, membro=membro, sinais=sinais)
        for k in nulos:
            nulos[k].append(float(_aval(resultado(pl[k], p["fechamento"], funding)["liquido"]).sum()))
        if (i + 1) % 20 == 0:
            print(f"placebo {i + 1}/{PLACEBOS}", flush=True)
    res = {k: avaliar(k, pesos, p, funding, nulos[k], rng) for k in nulos}
    diarios = [m["tudo"]["sharpe"] / np.sqrt(365) for m in res.values()] + [s / np.sqrt(365) for s in SHARPES_P4]
    for m in res.values():
        m["sharpe_deflacionado"] = sharpe_deflacionado(m["_liquido"].to_numpy(), 12, float(np.var(diarios, ddof=1)))
    refs = referencias(p, membro, res["E1a"]["_liquido"])
    for m in res.values():
        m.pop("_liquido")
    meses = membro[(membro.index >= AVAL_INI)].resample("MS").first()
    destino = RAIZ / "dados" / "e9" / "p6.json"
    destino.write_text(json.dumps({
        "registro": "estudos/e9/registro_p6_carteira.json", "n_testes": N_TESTES, "alfa_intervalo": ALFA,
        "dados": {"moedas_baixadas": int(p["fechamento"].notna().any().sum()), "moedas_no_universo": int(membro.any().sum()),
                  "primeiro_dia": str(p["fechamento"].index[0].date()), "ultimo_dia": str(p["fechamento"].index[-1].date()),
                  "dias_com_posicao_sem_arquivo_de_funding": sem_funding,
                  "universo_por_mes": {str(t.date()): list(meses.columns[meses.loc[t]]) for t in meses.index}},
        "resultados": res, "referencias_sem_custo": refs,
    }, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    registro = Registro(RAIZ / "dados" / "e9" / "experimentos.jsonl")
    impressao = impressao_dos_dados(p["fechamento"][["BTCUSDT"]].dropna().rename(columns={"BTCUSDT": "fechamento"}))
    for k, m in res.items():
        registro.anotar("P6", k, {"registro": "estudos/e9/registro_p6_carteira.json"}, impressao,
                        {c: m[c] for c in ("veredito", "sharpe", "oos_total", "ic_dev", "percentil_placebo", "custo_2x_total", "atraso_total")})
    print({k: (m["veredito"], round(m["tudo"]["sharpe"], 2), round(m["fora_da_amostra"]["total"], 3)) for k, m in res.items()})


if __name__ == "__main__":
    if sys.argv[1:2] not in (["universo"], ["medir"]):
        raise SystemExit(__doc__)
    main(sys.argv[1])
