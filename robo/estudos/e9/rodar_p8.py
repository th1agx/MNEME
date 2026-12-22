"""P8: tendência em cripto, câmbio e ouro, com previsões somadas e volatilidade alvo. Registro: registro_p8_varios_mercados.json.

Só lê CSVs públicos já baixados (P3 e baixar_p8.py); nenhuma ordem, nenhuma chave. Nada de 2026-02-01 em diante é aberto.

    uv run python estudos/e9/rodar_p8.py    # dados/e9/p8.json

Retornos somados sobre capital constante (sem juros compostos), como no P4 e no P6.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import rodar_p3 as p3  # noqa: E402
import rodar_p4 as p4  # noqa: E402
from rodar_p4 import ic_blocos, resumo  # noqa: E402

from mneme.laboratorio.registro import Registro, impressao_dos_dados  # noqa: E402
from mneme.laboratorio.validacao import holm  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
CARRY = RAIZ / "dados" / "binance_vision" / "carry"
P8 = RAIZ / "dados" / "p8"
AVAL_INI, OOS_INI, FIM = p4.AVAL_INI, p4.OOS_INI, p4.FIM
LONGO_INI = pd.Timestamp("2011-01-01", tz="UTC")
AQUECIMENTO_INI = pd.Timestamp("2021-01-01", tz="UTC")
CAMBIO = ("EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD")
MEDIAS = ((16, 64), (32, 128), (64, 256), (128, 512))
CANAIS = (40, 80, 160, 320)
ALVO, FAIXA, TETO_MULT, TETO_PREV = 0.15, 0.10, 2.5, 20.0
SPAN = {"cripto": 210, "cambio": 150, "ouro": 150}
BARRAS_ANO = {"cripto": 2190, "cambio": 1612, "ouro": 1612}  # câmbio e ouro: 31 barras de 4 h por semana
COMISSAO, SLIPPAGE_FX, MARGEM = 0.35e-4, 0.5e-4, 0.01
SEMANA = 42  # barras de 4 h
PLACEBOS, SORTEIOS = 200, 10_000
ITENS = ("sharpe_0_5", "dev_e_oos_positivos", "tres_de_cinco_periodos", "dois_de_tres_grupos", "seis_de_oito_regras",
         "sensibilidades_positivas", "acima_do_placebo", "alfa_positivo", "periodo_longo_positivo")


@dataclass(frozen=True)
class Mercado:
    nome: str
    grupo: str
    barras: pd.DataFrame  # abertura e fechamento de 4 h, só com mercado aberto
    barras_ano: int
    custo: float  # por lado, sobre o valor negociado
    usd_na_base: bool
    carrego: pd.Series  # juro da base menos o da cotação, ao ano, por barra
    margem: float  # da corretora, ao ano, sempre contra
    funding: pd.Series  # fração paga por quem está comprado na barra


# --- previsões (só com barras já fechadas) -----------------------------------------------------------------------------------

def volatilidade(fech: pd.Series, span: int) -> pd.Series:
    """Desvio padrão exponencial do retorno por barra."""
    return (fech / fech.shift(1) - 1).ewm(span=span, min_periods=span // 2).std()


def _cruas(fech: pd.Series, vol: pd.Series) -> dict[str, pd.Series]:
    f = {}
    for r, l in MEDIAS:
        dif = fech.ewm(span=r, min_periods=l, adjust=False).mean() - fech.ewm(span=l, min_periods=l, adjust=False).mean()
        f[f"media_{r}_{l}"] = dif / (fech * vol)
    for n in CANAIS:
        topo, fundo = fech.rolling(n, min_periods=n).max(), fech.rolling(n, min_periods=n).min()
        f[f"rompimento_{n}"] = ((fech - (topo + fundo) / 2) / (topo - fundo)).ewm(span=n // 4, adjust=False).mean()
    return f


@lru_cache
def fatores() -> tuple[dict[str, float], float]:
    """Escala de cada regra e multiplicador da soma, medidos num passeio aleatório simulado: nenhum dado de mercado entra."""
    c = pd.Series(1000 + 0.01 * np.cumsum(np.random.default_rng(8).normal(0, 1, 400_000)))
    cruas = _cruas(c, 0.01 / c)
    escala = {k: float(10 / s.abs().mean()) for k, s in cruas.items()}
    soma = sum((s * escala[k]).clip(-TETO_PREV, TETO_PREV) for k, s in cruas.items()) / len(cruas)
    return escala, float(10 / soma.abs().mean())


def previsoes(fech: pd.Series, vol: pd.Series) -> dict[str, pd.Series]:
    escala, _ = fatores()
    return {k: (s * escala[k]).clip(-TETO_PREV, TETO_PREV) for k, s in _cruas(fech, vol).items()}


def combinar(f: dict[str, pd.Series]) -> pd.Series:
    """Média simples das regras. Sem alguma delas (aquecimento), não há previsão."""
    return (sum(f.values()) / len(f) * fatores()[1]).clip(-TETO_PREV, TETO_PREV)


# --- tamanho -----------------------------------------------------------------------------------------------------------------

def pesos_por_grupo(ms: list[Mercado]) -> pd.Series:
    grupos = [m.grupo for m in ms]
    return pd.Series({m.nome: 1 / len(set(grupos)) / grupos.count(m.grupo) for m in ms})


def multiplicador(retornos: pd.DataFrame, pesos: pd.Series, minimo: int = 120) -> pd.Series:
    """No começo de cada mês, 1/raiz(p'Cp) com as correlações dos dias anteriores (negativas viram zero). Vale o mês inteiro."""
    saida = pd.Series(np.nan, retornos.index)
    p = pesos[retornos.columns].to_numpy()
    for t in retornos.index[(retornos.index.day == 1) | (np.arange(len(retornos)) == 0)]:
        antes = retornos[retornos.index < t]
        if len(antes) < minimo:
            saida[t] = 1.0
            continue
        c = antes.corr(min_periods=minimo).fillna(1.0).clip(lower=0).to_numpy()
        saida[t] = min(TETO_MULT, 1 / np.sqrt(p @ c @ p))
    return saida.ffill()


def aplicar_faixa(alvo: np.ndarray, meia_faixa: np.ndarray) -> np.ndarray:
    """Fora da faixa, negocia até a borda; dentro, não negocia."""
    pos, saida = 0.0, []
    for a, b in zip(alvo.tolist(), meia_faixa.tolist()):
        if pos < a - b:
            pos = a - b
        elif pos > a + b:
            pos = a + b
        saida.append(pos)
    return np.array(saida)


# --- resultado ---------------------------------------------------------------------------------------------------------------

def funding_por_barra(taxas: pd.Series, idx: pd.DatetimeIndex) -> pd.Series:
    """A liquidação no instante T é paga por quem segurou a barra que termina em T."""
    s = taxas.groupby((taxas.index - pd.Timedelta(milliseconds=1)).floor("4h")).sum()
    return s.reindex(idx).fillna(0.0)


def render(m: Mercado, decidida: np.ndarray, custo: float = 1.0, atraso: int = 0) -> pd.DataFrame:
    """Posição decidida no fechamento da barra t vale da abertura de t+1 até a abertura de t+2. Uma linha por barra."""
    b, passo = m.barras, 1 + atraso
    ab = b["abertura"].to_numpy(float)
    prox = np.r_[ab[1:], b["fechamento"].iloc[-1]]
    ret = 1 - ab / prox if m.usd_na_base else prox / ab - 1
    w = np.r_[np.zeros(passo), decidida[:-passo]]
    horas = np.r_[np.diff(b.index.as_unit("ns").asi8) / 3.6e12, 4.0]
    anos = horas / (24 * 365)
    carrego = w * (m.carrego.to_numpy(float) * anos - m.funding.to_numpy(float)) - np.abs(w) * m.margem * anos
    return pd.DataFrame({"bruto": w * ret, "custo": -np.abs(np.diff(w, prepend=0.0)) * m.custo * custo, "carrego": carrego, "peso": w}, b.index)


def girar(f: pd.Series, semanas: int, ini: pd.Timestamp, fim: pd.Timestamp) -> pd.Series:
    """Placebo: gira a previsão no tempo, em semanas inteiras, dentro da janela avaliada."""
    grade = pd.date_range(ini, fim, freq="4h", inclusive="left")
    g = pd.Series(np.roll(f.reindex(grade, method="ffill").to_numpy(), semanas * SEMANA), grade)
    return g.reindex(f.index[(f.index >= ini) & (f.index < fim)])


def _diario(s: pd.Series, ini: pd.Timestamp) -> pd.Series:
    d = s.groupby(s.index.floor("D")).sum()
    return d.reindex(pd.date_range(ini, FIM, freq="D", inclusive="left"), fill_value=0.0)


def _prever(m: Mercado) -> dict[str, pd.Series]:
    return previsoes(m.barras["fechamento"], volatilidade(m.barras["fechamento"], SPAN[m.grupo]))


def carteira(ms: list[Mercado], ini: pd.Timestamp, prev: dict[str, pd.Series] | None = None, pesos: pd.Series | None = None,
             vol_fixa: bool = False, custo: float = 1.0, atraso: int = 0, mult: pd.Series | None = None) -> dict:
    """Roda a receita a partir de `ini`, começando zerada. `prev` troca as previsões (uma regra só, placebo, só comprado)."""
    pesos = pesos_por_grupo(ms) if pesos is None else pesos
    if mult is None:
        fechos = pd.DataFrame({m.nome: m.barras["fechamento"].groupby(m.barras.index.floor("D")).last() for m in ms})
        fechos = fechos.reindex(pd.date_range(fechos.index[0], fechos.index[-1], freq="D")).ffill()
        mult = multiplicador((fechos / fechos.shift(1) - 1).dropna(how="all"), pesos)
    partes, posicao = {}, {}
    for m in ms:
        fech = m.barras["fechamento"]
        vol = volatilidade(fech, SPAN[m.grupo])
        if vol_fixa:
            vol = pd.Series(vol[(vol.index >= AQUECIMENTO_INI) & (vol.index < AVAL_INI)].median(), vol.index)
        f = combinar(_prever(m)) if prev is None else prev[m.nome]
        dentro = (fech.index >= ini) & (fech.index < FIM)
        idx = fech.index[dentro]
        media = ALVO * pesos[m.nome] * mult.reindex(idx, method="ffill").fillna(1.0) / (vol[idx] * np.sqrt(m.barras_ano))
        alvo = (media * f.reindex(idx) / 10).fillna(0.0)
        pos = aplicar_faixa(alvo.to_numpy(), (FAIXA * media).fillna(0.0).to_numpy())
        posicao[m.nome] = pd.Series(pos, idx)
        sub = replace(m, barras=m.barras[dentro], carrego=m.carrego[dentro], funding=m.funding[dentro])
        partes[m.nome] = render(sub, pos, custo, atraso)
    liquido = pd.DataFrame({k: _diario(r["bruto"] + r["custo"] + r["carrego"], ini) for k, r in partes.items()})
    return {"liquido": liquido.sum(axis=1), "por_mercado": liquido, "partes": partes, "posicao": posicao, "mult": mult}


# --- estatística -------------------------------------------------------------------------------------------------------------

def _sharpe(x: np.ndarray, eixo: int = -1) -> np.ndarray:
    return x.mean(eixo) / x.std(eixo, ddof=1) * np.sqrt(365)


def diferenca_sharpe(a: np.ndarray, b: np.ndarray, rng: np.random.Generator, bloco: int = 20, sorteios: int = SORTEIOS) -> dict:
    """Sharpe(a) - Sharpe(b), com bootstrap circular pareado. `p_unilateral`: fração dos sorteios em que a não supera b."""
    n = len(a)
    difs = []
    for _ in range(0, sorteios, 500):
        ini = rng.integers(0, n, (500, int(np.ceil(n / bloco)), 1))
        i = ((ini + np.arange(bloco)) % n).reshape(500, -1)[:, :n]
        difs.append(_sharpe(a[i]) - _sharpe(b[i]))
    d = np.concatenate(difs)
    return {"diferenca": float(_sharpe(a) - _sharpe(b)), "ic95": [float(np.quantile(d, q)) for q in (0.025, 0.975)],
            "p_unilateral": float((1 + (d <= 0).sum()) / (1 + len(d)))}


def ic_sharpe(x: np.ndarray, rng: np.random.Generator) -> list[float]:
    n = len(x)
    i = ((rng.integers(0, n, (4000, int(np.ceil(n / 20)), 1)) + np.arange(20)) % n).reshape(4000, -1)[:, :n]
    return [float(np.quantile(_sharpe(x[i]), q)) for q in (0.025, 0.975)]


def veredito(itens: dict[str, bool], limite_inferior: float) -> str:
    if not all(itens[k] for k in ITENS):
        return "nao_merece"
    return "evidencia_forte" if limite_inferior > 0 else "merece_sombra"


# --- leitura -----------------------------------------------------------------------------------------------------------------

def _barras_4h(h: pd.DataFrame) -> pd.DataFrame:
    return h[["abertura", "fechamento"]].resample("4h", origin="epoch").agg({"abertura": "first", "fechamento": "last"}).dropna()


def ler_cripto() -> list[Mercado]:
    ms = []
    for a in p4.ATIVOS:
        b = _barras_4h(p4.ler_horas(CARRY / "perp" / a))
        f = p3.ler_funding(CARRY / "funding" / a)
        zero = pd.Series(0.0, b.index)
        ms.append(Mercado(a, "cripto", b, BARRAS_ANO["cripto"], p4.TAXA + p4.SLIP[a], False, zero, 0.0, funding_por_barra(f, b.index)))
    return ms


def _ler_lado(par: str, lado: str) -> pd.DataFrame:
    partes = [pd.read_csv(a, header=None, names=["t", "abertura", "maxima", "minima", "fechamento"])
              for a in sorted((P8 / "velas_1h" / par).glob(f"{lado}-*.csv")) if a.stat().st_size > 10]
    d = pd.concat(partes)
    d.index = pd.to_datetime(d.pop("t"), utc=True)
    d = d[~d.index.duplicated()].sort_index()
    return d[d.index < FIM]


def _juro(moeda: str, idx: pd.DatetimeIndex) -> pd.Series:
    if moeda == "XAU":
        return pd.Series(0.0, idx)
    d = pd.read_csv(P8 / "juros" / f"{moeda}.csv")
    s = pd.Series(pd.to_numeric(d.iloc[:, 1], errors="coerce").to_numpy() / 100, pd.to_datetime(d.iloc[:, 0], utc=True)).ffill()
    return s.reindex(idx, method="ffill")


def ler_balcao(margem: float = MARGEM) -> tuple[list[Mercado], dict]:
    ms, spreads = [], {}
    for par in (*CAMBIO, "XAUUSD"):
        bid, ask = _ler_lado(par, "BID"), _ler_lado(par, "ASK")
        s = ((ask["fechamento"] - bid["fechamento"]) / bid["fechamento"]).dropna()
        spreads[par] = {"mediano_bps": float(s.median() * 1e4), "p90_bps": float(s.quantile(0.9) * 1e4), "horas": len(s)}
        b = _barras_4h(bid)
        grupo = "ouro" if par == "XAUUSD" else "cambio"
        ms.append(Mercado(par, grupo, b, BARRAS_ANO[grupo], float(s.median()) / 2 + COMISSAO + SLIPPAGE_FX, par.startswith("USD"),
                          _juro(par[:3], b.index) - _juro(par[3:], b.index), margem, pd.Series(0.0, b.index)))
    return ms, spreads


# --- execução ----------------------------------------------------------------------------------------------------------------

def _curto(r: pd.Series) -> dict:
    x = resumo(r)
    return {k: round(x[k], 4) for k in ("sharpe", "ao_ano", "maior_queda", "total")} | {"vol_ao_ano": round(float(r.std() * np.sqrt(365)), 4)}


def main() -> None:
    rng = np.random.default_rng(20261222)
    cripto = ler_cripto()
    balcao, spreads = ler_balcao()
    todos = cripto + balcao
    dados = {m.nome: {"barras": len(m.barras), "de": str(m.barras.index[0]), "ate": str(m.barras.index[-1]), "custo_por_lado_bps": m.custo * 1e4,
                      "maior_buraco_dias": float(m.barras.index.to_series().diff().max() / pd.Timedelta(days=1)),
                      "maior_salto": float((m.barras["fechamento"] / m.barras["fechamento"].shift(1) - 1).abs().max())} for m in todos}
    print(json.dumps(dados, indent=0)[:3500], flush=True)

    por_regra = {m.nome: _prever(m) for m in todos}
    prev = {k: combinar(f) for k, f in por_regra.items()}
    dez = {m.nome: pd.Series(10.0, m.barras.index) for m in todos}
    base = carteira(todos, AVAL_INI, prev)
    liq, mult = base["liquido"], base["mult"]
    rodar = lambda ms, ini=AVAL_INI, **k: carteira(ms, ini, k.pop("prev", prev), **k)["liquido"]  # noqa: E731

    comprado = rodar(todos, prev=dez)
    refs = {"so_comprado": comprado, "so_cripto": rodar(cripto), "so_cambio_e_ouro": rodar(balcao), "volatilidade_fixa": rodar(todos, vol_fixa=True),
            "pesos_iguais": rodar(todos, pesos=pd.Series(1 / len(todos), [m.nome for m in todos]))}
    sem_grupo = {g: rodar([m for m in todos if m.grupo != g]) for g in ("cripto", "cambio", "ouro")}
    regras = {k: rodar(todos, prev={n: f[k] for n, f in por_regra.items()}) for k in next(iter(por_regra.values()))}
    sens = {"custo_2x": rodar(todos, custo=2.0), "atraso_1_vela": rodar(todos, atraso=1), "margem_2pct": rodar(cripto + ler_balcao(0.02)[0])}
    longo = {"cambio_e_ouro": rodar(balcao, LONGO_INI), "so_cambio": rodar(balcao[:-1], LONGO_INI), "so_ouro": rodar(balcao[-1:], LONGO_INI),
             "cambio_e_ouro_so_comprado": rodar(balcao, LONGO_INI, prev=dez)}

    semanas = int((FIM - AVAL_INI) / pd.Timedelta(weeks=1))
    nulos = []
    for _ in range(PLACEBOS):
        k = int(rng.integers(5, semanas - 5))
        nulos.append(float(_sharpe(rodar(todos, prev={n: girar(f, k, AVAL_INI, FIM) for n, f in prev.items()}, mult=mult).to_numpy())))

    dev, oos = liq[liq.index < OOS_INI], liq[liq.index >= OOS_INI]
    periodos = p4.periodos(liq)
    pm = base["por_mercado"]
    grupos = {g: float(pm[[m.nome for m in todos if m.grupo == g]].to_numpy().sum()) for g in ("cripto", "cambio", "ouro")}
    beta = float(np.cov(liq, comprado)[0, 1] / comprado.var())
    alfa = float((liq - beta * comprado).mean() * 365)
    juntar = lambda c: float(sum(r[c].sum() for r in base["partes"].values()))  # noqa: E731
    lados = {n: float(sum((r["bruto"] + r["custo"] + r["carrego"])[s * r["peso"] > 0].sum() for r in base["partes"].values()))
             for n, s in (("compra", 1), ("venda", -1))}
    bruta = sum(_grade(r["peso"].abs()) for r in base["partes"].values())
    anos = len(liq) / 365
    comp = {"H2_mercados_contra_so_cripto": diferenca_sharpe(liq.to_numpy(), refs["so_cripto"].to_numpy(), rng),
            "H3_vol_corrente_contra_vol_fixa": diferenca_sharpe(liq.to_numpy(), refs["volatilidade_fixa"].to_numpy(), rng)}
    for c, p in zip(comp.values(), holm([c["p_unilateral"] for c in comp.values()])):
        c["p_holm"] = float(p)
    ic = ic_blocos(liq.to_numpy(), rng, 0.05)
    s = float(_sharpe(liq.to_numpy()))
    itens = dict(zip(ITENS, (
        s >= 0.5, dev.sum() > 0 and oos.sum() > 0, sum(v > 0 for v in periodos.values()) >= 3, sum(v > 0 for v in grupos.values()) >= 2,
        sum(r.sum() > 0 for r in regras.values()) >= 6, all(r.sum() > 0 for r in sens.values()), s > np.quantile(nulos, 0.95), alfa > 0,
        longo["cambio_e_ouro"].sum() > 0)))
    itens = {k: bool(v) for k, v in itens.items()}
    saida = {
        "registro": "estudos/e9/registro_p8_varios_mercados.json", "veredito_H1": veredito(itens, ic[0]), "itens": itens,
        "principal": {"tudo": _curto(liq), "desenvolvimento": _curto(dev), "fora_da_amostra": _curto(oos), "ic95_retorno_ao_ano": ic,
                      "ic95_sharpe": ic_sharpe(liq.to_numpy(), rng), "por_periodo": periodos, "por_grupo": grupos, "por_mercado": pm.sum().to_dict(),
                      "por_lado": lados, "bruto": juntar("bruto"), "custo_negociacao": juntar("custo"), "carrego": juntar("carrego"),
                      "alfa_ao_ano_contra_so_comprado": alfa, "beta_contra_so_comprado": beta,
                      "exposicao_bruta": {"media": float(bruta.mean()), "maxima": float(bruta.max())},
                      "ajustes_por_dia": float(sum((r["custo"] < 0).sum() for r in base["partes"].values()) / len(liq)),
                      "giro_ao_ano": float(sum(r["peso"].diff().abs().sum() for r in base["partes"].values()) / anos),
                      "multiplicador": {"primeiro": float(mult[mult.index >= AVAL_INI].iloc[0]), "ultimo": float(mult.iloc[-1])}},
        "placebo_sharpe": {"n": PLACEBOS, "mediana": float(np.median(nulos)), "p95": float(np.quantile(nulos, 0.95)),
                           "percentil": float(100 * np.mean(np.array(nulos) < s))},
        "comparacoes": comp, "referencias": {k: _curto(r) for k, r in refs.items()}, "sem_o_grupo": {k: _curto(r) for k, r in sem_grupo.items()},
        "por_regra": {k: _curto(r) for k, r in regras.items()}, "sensibilidades": {k: _curto(r) for k, r in sens.items()},
        "periodo_longo_2011_2026": {k: _curto(r) | {"ic95_sharpe": ic_sharpe(r.to_numpy(), rng)} for k, r in longo.items()},
        "longo_por_ano": {str(a): float(v) for a, v in longo["cambio_e_ouro"].groupby(longo["cambio_e_ouro"].index.year).sum().items()},
        "dados": dados, "spreads": spreads, "fatores_da_simulacao": {"escala": fatores()[0], "multiplicador_da_soma": fatores()[1]},
    }
    (RAIZ / "dados" / "e9" / "p8.json").write_text(json.dumps(saida, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    Registro(RAIZ / "dados" / "e9" / "experimentos.jsonl").anotar(
        "P8", "tendencia_11_mercados", {"registro": "estudos/e9/registro_p8_varios_mercados.json"}, impressao_dos_dados(todos[0].barras),
        {"veredito": saida["veredito_H1"], "sharpe": s, "itens": itens, "comparacoes": comp})
    print(json.dumps({k: v for k, v in saida.items() if k not in ("dados", "fatores_da_simulacao")}, ensure_ascii=False, indent=1, default=float))


def _grade(s: pd.Series) -> pd.Series:
    return s.reindex(pd.date_range(AVAL_INI, FIM, freq="4h", inclusive="left"), method="ffill").fillna(0.0)


if __name__ == "__main__":
    main()
