"""P9: fluxo de ordens negócio a negócio prevendo 15 e 60 min em ETH e SOL. Registro: registro_p9_fluxo_ordens.json.

Só lê os arquivos públicos baixados por baixar_p9.py; nenhuma ordem, nenhuma chave. Nada de 2026-02-01 em diante é aberto.

    uv run python estudos/e9/rodar_p9.py preparar futuro ETHUSDT   # um por mercado e ativo: dados/p9/agregado/
    uv run python estudos/e9/rodar_p9.py medir                     # dados/e9/p9.json
"""

from __future__ import annotations

import json
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.csv as pcsv
from sklearn.ensemble import HistGradientBoostingRegressor

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from baixar_p9 import ATIVOS, MESES  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
P9 = RAIZ / "dados" / "p9"
FUNDING = RAIZ / "dados" / "binance_vision" / "carry" / "funding"
FIM = pd.Timestamp("2026-02-01", tz="UTC")
DIA = 86_400_000
JANELAS = (1, 5, 15)
PRAZOS = (15, 60)
TAXA_BPS, MAKER_BPS = 5.0, 2.0
SLIP_BPS = {"ETHUSDT": 1.0, "SOLUSDT": 2.0}
DEFEITOS = {("futuro", "SOLUSDT"): ("2025-07-16 16:40", "2025-07-16 17:10")}
MESES_MINIMOS, INTERVALO_MIN = 4, 60
COBERTURA, ALFA = 0.05, 0.05 / 82
PLACEBOS, SORTEIOS = 200, 50_000
PONTOS_7D = 2016  # pontos de 5 min
_P = [*(f"r{k}" for k in (1, 5, 15, 60)), "vol60", "pos60", "hora", *(f"r{k}_z" for k in (1, 5, 15, 60))]
_V = [*_P, *(f"imb{k}" for k in JANELAS)]
COLUNAS = {"P": _P, "V": _V, "F": [*_V, *(f"{n}{k}" for n in ("grande", "spot_menos_futuro", "absorcao", "conc") for k in JANELAS)]}
CRITERIOS = ("ops_200", "limite_inferior", "melhor_que_V", "melhor_que_P", "tres_de_quatro_blocos", "atraso", "placebo")


# --- negócios → agregados ----------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Negocios:
    t: np.ndarray  # ms, em ordem
    preco: np.ndarray
    qtd: np.ndarray
    compra: np.ndarray  # verdadeiro quando quem agrediu comprou


def ler_zip(arquivo: Path) -> Negocios:
    """O futuro vem com cabeçalho e o spot não; o spot de 2025 em diante vem em microssegundos."""
    with zipfile.ZipFile(arquivo) as z:
        nome = z.namelist()[0]
        with z.open(nome) as f:
            primeira = f.readline().decode().strip()
        nomes = [f"c{i}" for i in range(primeira.count(",") + 1)]
        usa = ["c1", "c2", "c5", "c6"]
        with z.open(nome) as f:
            leitor = pcsv.open_csv(
                pa.PythonFile(f), pcsv.ReadOptions(column_names=nomes, skip_rows=0 if primeira[0].isdigit() else 1, block_size=1 << 25),
                convert_options=pcsv.ConvertOptions(include_columns=usa, column_types={"c1": pa.float64(), "c2": pa.float64(), "c5": pa.int64(), "c6": pa.bool_()}))
            lotes = [[c.to_numpy(zero_copy_only=False) for c in lote.columns] for lote in leitor]
    preco, qtd, t, maker = (np.concatenate(c) for c in zip(*lotes))
    if t[0] > 1e14:
        t = t // 1000
    if (np.diff(t) < 0).any():
        o = np.argsort(t, kind="stable")
        preco, qtd, t, maker = preco[o], qtd[o], t[o], maker[o]
    return Negocios(t, preco, qtd, ~maker)


def corrigir_escala(n: Negocios, mercado: str, ativo: str) -> Negocios:
    """Defeito na origem: em DEFEITOS a quantidade vem 100 vezes maior e sempre inteira (o normal é 94% com fração). Ver adendo_p9.md."""
    if (mercado, ativo) not in DEFEITOS:
        return n
    ini, fim = (int(pd.Timestamp(x, tz="UTC").timestamp() * 1000) for x in DEFEITOS[mercado, ativo])
    a, b = np.searchsorted(n.t, [ini, fim])
    qtd = n.qtd.copy()
    inteira = np.abs(qtd[a:b] - np.round(qtd[a:b])) < 1e-9
    bordas = np.flatnonzero(np.diff(np.r_[False, inteira, False].astype(int)))
    for i, j in zip(bordas[::2], bordas[1::2]):
        if j - i >= 50:
            qtd[a + i:a + j] /= 100
    return Negocios(n.t, n.preco, qtd, n.compra)


class Agregador:
    """Recebe os meses em ordem. Guarda só os histogramas diários de tamanho, para o limiar dos 7 dias anteriores."""

    FAIXA, ZERO, N = 0.01, 1000, 3500  # faixas de 1% no valor em dólares

    def __init__(self) -> None:
        self.hist: dict[int, np.ndarray] = {}
        self.limiares: dict[int, float] = {}

    def _limiar(self, dia: int) -> float:
        antes = [self.hist.get(dia - k) for k in range(1, 8)]
        if any(h is None for h in antes):
            return np.nan
        ac = np.cumsum(sum(antes))
        return float(np.exp((np.searchsorted(ac, 0.99 * ac[-1]) + 0.5 - self.ZERO) * self.FAIXA))

    def agregar(self, n: Negocios) -> dict[str, pd.DataFrame]:
        valor = n.preco * n.qtd
        dia = n.t // DIA
        d0, d1 = int(dia[0]), int(dia[-1])
        faixa = np.clip(np.floor(np.log(np.maximum(valor, 1e-9)) / self.FAIXA).astype(np.int64) + self.ZERO, 0, self.N - 1)
        h = np.bincount((dia - d0) * self.N + faixa, minlength=(d1 - d0 + 1) * self.N).reshape(-1, self.N)
        self.hist.update({d0 + i: h[i] for i in range(len(h))})
        lim = np.array([self._limiar(d) for d in range(d0, d1 + 1)])
        self.limiares.update({d0 + i: float(v) for i, v in enumerate(lim)})

        com_sinal = np.where(n.compra, valor, -valor)
        m0 = int(n.t[0] // 60_000)
        m = n.t // 60_000 - m0
        nm = int(m[-1]) + 1
        grande = valor > lim[dia - d0]
        soma = lambda peso, onde=slice(None): np.bincount(m[onde], peso[onde], nm)  # noqa: E731
        corte = np.searchsorted(m, np.arange(nm))  # primeiro negócio de cada minuto
        tem = np.bincount(m, minlength=nm) > 0
        fecha, maxima, minima = (np.full(nm, np.nan) for _ in range(3))
        ini = corte[tem]
        fecha[tem] = n.preco[np.r_[ini[1:], len(m)] - 1]
        maxima[tem], minima[tem] = np.maximum.reduceat(n.preco, ini), np.minimum.reduceat(n.preco, ini)
        fim = pd.to_datetime((np.arange(nm) + m0 + 1) * 60_000, unit="ms", utc=True)  # o índice é o fim do minuto
        minuto = pd.DataFrame({"vol": soma(valor), "saldo": soma(com_sinal), "vol_g": soma(valor, grande), "saldo_g": soma(com_sinal, grande),
                               "n_g": np.bincount(m[grande], minlength=nm).astype(float), "fecha": fecha, "maxima": maxima, "minima": minima}, fim)
        sem = np.isnan(lim)[(np.arange(nm) + m0) // 1440 - d0]
        minuto.loc[sem, ["vol_g", "saldo_g", "n_g"]] = np.nan

        s0 = m0 * 60
        seg = np.bincount(n.t // 1000 - s0, valor, nm * 60)
        g = np.arange(-(-s0 // 300) * 300, s0 + nm * 60 + 1, 300)  # pontos de 5 min, em segundos
        grade = pd.DataFrame(index=pd.to_datetime(g, unit="s", utc=True))
        for nome, ms in (("p0", 0), ("p2", 2_000), ("p60", 60_000), ("p62", 62_000)):
            i = np.searchsorted(n.t, g * 1000 + ms)
            grade[nome] = np.where(i < len(n.t), n.preco[np.minimum(i, len(n.t) - 1)], np.nan)
        for k in JANELAS:
            w = k * 60
            col = np.full(len(g), np.nan)
            ok = np.flatnonzero(g - w >= s0)
            if len(ok):
                x = seg[(g[ok] - s0 - w)[:, None] + np.arange(w)]
                total = x.sum(1)
                col[ok] = np.partition(x, w - 10, axis=1)[:, w - 10:].sum(1) / np.where(total > 0, total, np.nan)
            grade[f"conc{k}"] = col
        return {"minuto": minuto, "grade": grade}


def preparar(mercado: str, ativo: str) -> None:
    a, partes = Agregador(), {"minuto": [], "grade": []}
    for mes in MESES:
        n = corrigir_escala(ler_zip(P9 / "brutos" / f"{mercado}-{ativo}-{mes}.zip"), mercado, ativo)
        if pd.Timestamp(int(n.t[-1]), unit="ms", tz="UTC") >= FIM:
            raise RuntimeError("negócio fora do bloco de exploração")
        for k, v in a.agregar(n).items():
            partes[k].append(v)
        print(mercado, ativo, mes, f"{len(n.t):,}", flush=True)
    destino = P9 / "agregado"
    destino.mkdir(parents=True, exist_ok=True)
    for k, v in partes.items():
        pd.concat(v).groupby(level=0).first().to_parquet(destino / f"{mercado}-{ativo}-{k}.parquet")  # a virada do mês aparece nos dois arquivos


# --- atributos (em t só entra negócio com hora anterior a t) ------------------------------------------------------------------

def absorcao(r: pd.Series, saldo: pd.Series, n: int = PONTOS_7D) -> pd.Series:
    """Quanto o retorno fugiu do esperado para aquele saldo, em desvios, com a relação medida só nos pontos anteriores."""
    x, y = saldo.shift(1).rolling(n, min_periods=n), r.shift(1).rolling(n, min_periods=n)
    b = y.cov(saldo.shift(1)) / x.var()
    esperado = y.mean() + b * (saldo - x.mean())
    return (r - esperado) / np.sqrt((y.var() - b**2 * x.var()).clip(lower=1e-24))


def atributos(fut: pd.DataFrame, spot: pd.DataFrame, grade: pd.DataFrame) -> pd.DataFrame:
    minutos = pd.date_range(fut.index[0], fut.index[-1], freq="1min")
    fut, spot = fut.reindex(minutos), spot.reindex(minutos)
    lc = np.log(fut["fecha"].ffill())
    hi = np.log(fut["maxima"]).fillna(lc).rolling(60, min_periods=40).max()
    lo = np.log(fut["minima"]).fillna(lc).rolling(60, min_periods=40).min()
    x = pd.DataFrame({f"r{k}": lc.diff(k) for k in (1, 5, 15, 60)}, minutos)
    x["vol60"] = lc.diff().rolling(60, min_periods=40).std()
    x["pos60"] = (lc - lo) / (hi - lo)
    x["hora"] = minutos.hour.astype(float)
    for k in (1, 5, 15, 60):
        x[f"r{k}_z"] = x[f"r{k}"] / x["vol60"]
    soma = lambda s, k: s.rolling(k).sum()  # noqa: E731
    imb = lambda d, k: soma(d["saldo"].fillna(0), k) / soma(d["vol"].fillna(0), k)  # noqa: E731
    for k in JANELAS:
        x[f"imb{k}"] = imb(fut, k)
        x[f"spot_menos_futuro{k}"] = imb(spot, k) - x[f"imb{k}"]
        x[f"grande{k}"] = (soma(fut["saldo_g"], k) / soma(fut["vol_g"], k)).clip(-1, 1).where(soma(fut["n_g"], k).round() != 0, 0.0)
        x[f"_saldo{k}"] = soma(fut["saldo"].fillna(0), k) / 1e6
    x = x.reindex(grade.index)
    for k in JANELAS:
        x[f"absorcao{k}"] = absorcao(x[f"r{k}"], x[f"_saldo{k}"])
        x[f"conc{k}"] = grade[f"conc{k}"]
    x.loc[x["grande15"].isna() | fut["n_g"].reindex(x.index).isna(), [f"grande{k}" for k in JANELAS]] = np.nan
    return x[COLUNAS["F"]].replace([np.inf, -np.inf], np.nan)


# --- modelo e operações ------------------------------------------------------------------------------------------------------

def dobras(idx: pd.DatetimeIndex, prazo: int) -> list[tuple[np.ndarray, np.ndarray]]:
    mes = idx.tz_localize(None).to_period("M")
    saida = []
    for m in sorted(mes.unique())[MESES_MINIMOS:]:
        inicio = m.start_time.tz_localize("UTC")
        saida.append((np.flatnonzero(idx + pd.Timedelta(minutes=prazo + INTERVALO_MIN) <= inicio), np.flatnonzero(mes == m)))
    return saida


def modelo() -> HistGradientBoostingRegressor:
    return HistGradientBoostingRegressor(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=500, l2_regularization=1.0,
                                         random_state=0)


def prever(x: pd.DataFrame, y: pd.Series, prazo: int) -> pd.DataFrame:
    partes = []
    for tr, te in dobras(x.index, prazo):
        m = modelo().fit(x.iloc[tr], y.iloc[tr])
        limite = np.quantile(np.abs(m.predict(x.iloc[tr])), 1 - COBERTURA)
        partes.append(pd.DataFrame({"prev": m.predict(x.iloc[te]), "limite": limite}, x.index[te]))
    return pd.concat(partes)


def operar(q: pd.DataFrame, prazo: int, custo: float, funding: pd.Series) -> pd.DataFrame:
    """Uma posição por vez. `ret` em bps; o funding é cobrado de quem está posicionado depois de t e até t + prazo."""
    sinal = q[(q["prev"].abs() >= q["limite"]) & q["ret"].notna()]
    livre, fica = pd.Timestamp.min.tz_localize("UTC"), []
    passo = pd.Timedelta(minutes=prazo)
    for i, t in enumerate(sinal.index):
        if t >= livre:
            fica.append(i)
            livre = t + passo
    o = sinal.iloc[fica]
    lado = np.sign(o["prev"]).to_numpy()
    ac = np.r_[0.0, np.cumsum(funding.to_numpy())]
    pago = ac[funding.index.searchsorted(o.index + passo, side="right")] - ac[funding.index.searchsorted(o.index, side="right")]
    bruto = lado * o["ret"].to_numpy()
    fund = -lado * pago * 1e4
    return pd.DataFrame({"lado": lado, "bruto": bruto, "funding": fund, "liquido": bruto + fund - custo}, o.index)


def _por_dia(o: pd.DataFrame, dias: pd.DatetimeIndex) -> tuple[np.ndarray, np.ndarray]:
    g = o["liquido"].groupby(o.index.floor("D")).agg(["sum", "count"]).reindex(dias, fill_value=0)
    return g["sum"].to_numpy(float), g["count"].to_numpy(float)


def _medias(pares: list, rng: np.random.Generator, sorteios: int = SORTEIOS) -> list[np.ndarray]:
    """Médias por operação em sorteios de dias inteiros; os mesmos dias para todos os pares."""
    n, partes = len(pares[0][0]), []
    for _ in range(0, sorteios, 5000):
        i = rng.integers(0, n, (5000, n))
        with np.errstate(invalid="ignore", divide="ignore"):
            partes.append([s[i].sum(1) / c[i].sum(1) for s, c in pares])
    return [np.concatenate(p) for p in zip(*partes)]


def limite_inferior(o: pd.DataFrame, dias: pd.DatetimeIndex, alfa: float, rng: np.random.Generator) -> float:
    return float(np.nanquantile(_medias([_por_dia(o, dias)], rng)[0], alfa))


def limite_diferenca(a: pd.DataFrame, b: pd.DataFrame, dias: pd.DatetimeIndex, rng: np.random.Generator) -> float:
    x, y = _medias([_por_dia(a, dias), _por_dia(b, dias)], rng)
    return float(np.nanquantile(x - y, 0.025))


def veredito(c: dict[str, bool]) -> str:
    return "vai_para_confirmacao" if all(c[k] for k in CRITERIOS) else "sem_vantagem_medida"


# --- execução ----------------------------------------------------------------------------------------------------------------

def carregar(ativo: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    ler = lambda m, k: pd.read_parquet(P9 / "agregado" / f"{m}-{ativo}-{k}.parquet")  # noqa: E731
    fut, spot, grade = ler("futuro", "minuto"), ler("spot", "minuto"), ler("futuro", "grade")
    grade = grade.reindex(pd.date_range(grade.index[0], grade.index[-1], freq="5min"))
    grade = grade[grade.index < FIM]
    return atributos(fut, spot, grade), grade


def retorno(grade: pd.DataFrame, prazo: int, atraso: bool = False) -> pd.Series:
    entra, sai = ("p62", "p60") if atraso else ("p2", "p0")
    return (grade[sai].shift(-prazo // 5) / grade[entra] - 1) * 1e4


def _resumo(o: pd.DataFrame) -> dict:
    if o.empty:
        return {"operacoes": 0}
    return {"operacoes": len(o), "bruto_bps": float(o["bruto"].mean()), "liquido_bps": float(o["liquido"].mean()), "funding_bps": float(o["funding"].mean()),
            "acerto_bruto": float((o["bruto"] > 0).mean()), "compras": int((o["lado"] > 0).sum()),
            "bruto_compra_bps": float(o["bruto"][o["lado"] > 0].mean()), "bruto_venda_bps": float(o["bruto"][o["lado"] < 0].mean())}


def medir(ativo: str, prazo: int) -> dict:
    import rodar_p3 as p3
    rng = np.random.default_rng([20261222, prazo, ATIVOS.index(ativo)])
    funding = p3.ler_funding(FUNDING / ativo)
    x, grade = carregar(ativo)
    y = retorno(grade, prazo)
    ok = y.notna() & x[["grande15", "absorcao15"]].notna().all(axis=1)
    custo = 2 * (TAXA_BPS + SLIP_BPS[ativo])
    prev = {k: prever(x.loc[ok, c], y[ok], prazo) for k, c in COLUNAS.items()}
    ini = prev["F"].index[0].floor("D")
    idx = pd.date_range(ini, FIM, freq="5min", inclusive="left")
    dias = pd.date_range(ini, FIM, freq="D", inclusive="left")
    q = {k: p.reindex(idx).assign(ret=y.reindex(idx)) for k, p in prev.items()}
    ops = {k: operar(v, prazo, custo, funding) for k, v in q.items()}
    f = ops["F"]
    atraso = operar(q["F"].assign(ret=retorno(grade, prazo, atraso=True).reindex(idx)), prazo, custo, funding)
    nulos = []
    for d in rng.choice(np.arange(3, len(dias) - 3), PLACEBOS, replace=False):
        g = q["F"].copy()
        g[["prev", "limite"]] = np.roll(g[["prev", "limite"]].to_numpy(), int(d) * 288, axis=0)
        nulos.append(operar(g, prazo, custo, funding)["liquido"].mean())
    blocos = [float(f["liquido"][(f.index >= a) & (f.index < b)].mean()) for a, b in zip(*(lambda c: (c[:-1], c[1:]))(pd.date_range(ini, FIM, periods=5)))]
    media = float(f["liquido"].mean())
    lim = limite_inferior(f, dias, ALFA, rng)
    dif = {k: limite_diferenca(f, ops[k], dias, rng) for k in ("V", "P")}
    c = {"ops_200": len(f) >= 200, "limite_inferior": lim > 0, "melhor_que_V": dif["V"] > 0, "melhor_que_P": dif["P"] > 0,
         "tres_de_quatro_blocos": sum(b > 0 for b in blocos) >= 3, "atraso": bool(atraso["liquido"].mean() > 0),
         "placebo": bool(media > np.quantile(nulos, 0.95))}
    corr = {k: {"linear": float(v["prev"].corr(v["ret"])), "postos": float(v["prev"].corr(v["ret"], method="spearman"))} for k, v in q.items()}
    return {"veredito": veredito(c), "criterios": c, "custo_bps": custo, "modelos": {k: _resumo(o) for k, o in ops.items()}, "correlacao": corr,
            "limite_inferior_bps": lim, "ic95_liquido_bps": [limite_inferior(f, dias, a, rng) for a in (0.025, 0.975)], "limite_diferenca_bps": dif,
            "liquido_por_bloco_bps": blocos, "liquido_com_atraso_bps": float(atraso["liquido"].mean()),
            "liquido_maker_otimista_bps": float((f["bruto"] + f["funding"]).mean() - 2 * MAKER_BPS),
            "placebo": {"n": PLACEBOS, "mediana": float(np.median(nulos)), "p95": float(np.quantile(nulos, 0.95)),
                        "percentil": float(100 * np.mean(np.array(nulos) < media))},
            "teste": {"de": str(ini.date()), "ate": str(dias[-1].date()), "dias": len(dias), "pontos": int(prev["F"].shape[0])},
            "desvio_do_retorno_bps": float(y.reindex(idx).std())}


def main() -> None:
    from mneme.laboratorio.registro import Registro, impressao_dos_dados
    res = {}
    registro = Registro(RAIZ / "dados" / "e9" / "experimentos.jsonl")
    for ativo in ATIVOS:
        impressao = impressao_dos_dados(pd.read_parquet(P9 / "agregado" / f"futuro-{ativo}-minuto.parquet").rename(columns={"fecha": "fechamento", "vol": "volume"}))
        for prazo in PRAZOS:
            r = res[f"{ativo}_{prazo}min"] = medir(ativo, prazo)
            registro.anotar("P9", f"{ativo}_{prazo}min", {"registro": "estudos/e9/registro_p9_fluxo_ordens.json"}, impressao,
                            {k: r[k] for k in ("veredito", "criterios", "limite_inferior_bps")} | {"F": r["modelos"]["F"]})
            print(ativo, prazo, json.dumps(r, ensure_ascii=False, default=float), flush=True)
    encerra = not any(r["modelos"]["F"].get("bruto_bps", -1) > r["custo_bps"] for r in res.values())
    (RAIZ / "dados" / "e9" / "p9.json").write_text(json.dumps(
        {"registro": "estudos/e9/registro_p9_fluxo_ordens.json", "alfa": ALFA, "criterio_de_parada_atingido": encerra, "resultados": res},
        ensure_ascii=False, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:2] == ["preparar"] and len(sys.argv) == 4:
        preparar(sys.argv[2], sys.argv[3])
    elif sys.argv[1:] == ["medir"]:
        main()
    else:
        raise SystemExit(__doc__)
