"""P1: posicionamento e liquidez nos futuros da Binance, só no bloco de exploração.

Registro (gravado antes de olhar os dados): estudos/e9/registro_p1_posicionamento.json. Este script segue o registro; qualquer
desvio fica registrado lá com data. Só lê CSVs públicos de data.binance.vision (estudos/e9/baixar_p1.sh); nenhuma ordem.

    python estudos/e9/rodar_p1.py dados/binance_vision dados/e9/p1.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

INICIO, FIM = pd.Timestamp("2024-12-01", tz="UTC"), pd.Timestamp("2026-02-01", tz="UTC")
ATIVOS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
HORIZONTES = (15, 60)
CUSTO_BPS = 10.0
LIMIAR = 2.0
JANELA_Z = 7 * 288  # 7 dias de passos de 5 min
MINIMO_Z = 3 * 288
FAMILIA = 4 * len(ATIVOS) * len(HORIZONTES)
SORTEIOS = 5000
PLACEBO_PASSOS = 3 * 288
MIN_N = 200
PASSO = pd.Timedelta(minutes=5)
MINUTO = pd.Timedelta(minutes=1)


def _data_do_arquivo(arq: Path) -> pd.Timestamp | None:
    """O nome diz o dia (AAAA-MM-DD) ou o mês (AAAA-MM) do arquivo."""
    achado = re.search(r"(\d{4}-\d{2}(?:-\d{2})?)\.csv$", arq.name)
    return pd.Timestamp(achado.group(1)) if achado else None


def _csvs(pasta: Path) -> list[Path]:
    """Só arquivos do bloco de exploração. Proteção de período (adendo de 13/12/2026): arquivo de FIM em diante, ou sem data no
    nome, nunca é aberto. A confirmação e o selado ficam fora mesmo que alguém os baixe para a mesma pasta."""
    limite = FIM.tz_localize(None)
    return [a for a in sorted(pasta.glob("*.csv")) if (d := _data_do_arquivo(a)) is not None and d < limite]


def ler_klines(pasta: Path) -> pd.DataFrame:
    partes = []
    for arq in _csvs(pasta):
        d = pd.read_csv(arq, header=None, usecols=[0, 1, 4], names=["t", "abertura", "fechamento"], dtype=str)
        d = d[d["t"].str.isdigit()]
        partes.append(d)
    v = pd.concat(partes)
    t = v["t"].astype("int64")
    unidade = "us" if t.max() > 1e14 else "ms"
    v.index = pd.to_datetime(t, unit=unidade, utc=True)
    v = v[["abertura", "fechamento"]].astype(float)
    v = v[~v.index.duplicated()].sort_index()
    v = v[v.index < FIM]  # nenhuma vela de FIM em diante, nem a que um prazo de 60 min alcançaria
    return v.reindex(pd.date_range(v.index[0], v.index[-1], freq="1min"))


def ler_metrics(pasta: Path) -> pd.DataFrame:
    m = pd.concat([pd.read_csv(a) for a in _csvs(pasta)])
    m.index = pd.to_datetime(m["create_time"], utc=True)
    m = m[~m.index.duplicated()].sort_index()
    m = m[m.index < FIM]
    m = m[["sum_open_interest", "count_long_short_ratio", "sum_toptrader_long_short_ratio"]].astype(float)
    # Registro: um valor marcado em t só é usado a partir de t + 5 min.
    m.index = m.index + PASSO
    return m


def ler_profundidade(pasta: Path) -> pd.Series:
    """Desequilíbrio (compra - venda)/(compra + venda) em notional até ±1%, por foto. A coluna é acumulada desde o preço."""
    partes = []
    for arq in _csvs(pasta):
        d = pd.read_csv(arq, usecols=["timestamp", "percentage", "notional"])
        d = d[d["percentage"].isin([-1.0, 1.0])]
        p = d.pivot_table(index="timestamp", columns="percentage", values="notional", aggfunc="last")
        if -1.0 in p and 1.0 in p:
            partes.append((p[-1.0] - p[1.0]) / (p[-1.0] + p[1.0]))
    s = pd.concat(partes)
    s.index = pd.to_datetime(s.index, utc=True)
    s = s[~s.index.duplicated()].sort_index()
    return s[s.index < FIM]


def asof(serie: pd.Series | pd.DataFrame, grade: pd.DatetimeIndex, tolerancia: pd.Timedelta):
    """Último valor com hora <= t, desde que não mais velho que a tolerância (lacuna vira NaN, sem sinal)."""
    base = serie.to_frame("v") if isinstance(serie, pd.Series) else serie
    alvo = pd.DataFrame(index=grade).rename_axis("t").reset_index()
    fonte = base.rename_axis("t").reset_index().rename(columns={"t": "t_fonte"})
    junto = pd.merge_asof(alvo, fonte, left_on="t", right_on="t_fonte", direction="backward", tolerance=tolerancia)
    junto = junto.set_index("t").drop(columns="t_fonte")
    return junto["v"] if isinstance(serie, pd.Series) else junto


def z_passado(x: pd.Series) -> pd.Series:
    """Média e desvio só dos 7 dias até t (inclusive o valor de t, já conhecido em t)."""
    r = x.rolling(JANELA_Z, min_periods=MINIMO_Z)
    return (x - r.mean()) / r.std()


def sinais(v: pd.DataFrame, m: pd.DataFrame, imb: pd.Series) -> dict[str, pd.Series]:
    grade = pd.date_range(max(INICIO, v.index[0].ceil("5min")), FIM - PASSO, freq="5min")
    mm = asof(m, grade, PASSO)
    # Vela de 1 min aberta em t-1 fecha em t: o fechamento conhecido na decisão em t.
    preco = v["fechamento"].shift(1).reindex(grade)
    r15 = np.log(preco).diff(3)
    doi15 = np.log(mm["sum_open_interest"]).diff(3)
    zr, zoi = z_passado(r15), z_passado(doi15)
    z_mult = z_passado(mm["count_long_short_ratio"])
    z_top = z_passado(mm["sum_toptrader_long_short_ratio"])
    z_imb = z_passado(asof(imb, grade, pd.Timedelta(minutes=2)))

    def lado(z: pd.Series, sentido: int) -> pd.Series:
        return pd.Series(np.where(z > LIMIAR, sentido, np.where(z < -LIMIAR, -sentido, 0)), index=grade)

    extremo = zr.abs() > LIMIAR
    contra = -np.sign(r15)
    return {
        "H-POS-1": lado(z_mult, -1),
        "H-POS-2": lado(z_top - z_mult, 1),
        "H-OI-1": pd.Series(np.where(extremo & (zoi < -LIMIAR), contra, 0), index=grade),
        "H-DEPTH-1": lado(z_imb, 1),
        "base-OI": pd.Series(np.where(extremo, contra, 0), index=grade),
    }


def operar(sinal: pd.Series, v: pd.DataFrame, horizonte: int, atraso_min: int = 1) -> pd.DataFrame:
    """Entra na abertura do minuto t + atraso e sai no fechamento do último minuto do prazo; sem sobreposição."""
    abre, fecha = v["abertura"], v["fechamento"]
    saida_livre = pd.Timestamp.min.tz_localize("UTC")
    linhas = []
    for t, d in sinal[sinal != 0].items():
        if t < saida_livre:
            continue
        entra = t + atraso_min * MINUTO
        sai = entra + (horizonte - 1) * MINUTO
        pe, ps = abre.get(entra, np.nan), fecha.get(sai, np.nan)
        if not (np.isfinite(pe) and np.isfinite(ps)):
            continue
        bruto = d * np.log(ps / pe) * 1e4
        linhas.append((entra, int(d), bruto))
        saida_livre = sai + MINUTO
    o = pd.DataFrame(linhas, columns=["entrada", "direcao", "bruto_bps"])
    o["liquido_bps"] = o["bruto_bps"] - CUSTO_BPS
    return o


def ic_por_dias(o: pd.DataFrame, rng: np.random.Generator) -> dict:
    dias = o.groupby(o["entrada"].dt.floor("D"))["liquido_bps"].agg(["sum", "count"])
    s, c = dias["sum"].to_numpy(), dias["count"].to_numpy()
    idx = rng.integers(0, len(dias), size=(SORTEIOS, len(dias)))
    medias = s[idx].sum(1) / c[idx].sum(1)
    a = 0.05 / FAMILIA
    return {"ic95": [float(np.quantile(medias, 0.025)), float(np.quantile(medias, 0.975))],
            "ic_bonferroni": [float(np.quantile(medias, a / 2)), float(np.quantile(medias, 1 - a / 2))]}


def limite_bonferroni(o: pd.DataFrame, semente: int, sorteios: int = 200_000, lote: int = 10_000) -> float:
    """S1 do adendo: o limite inferior de Bonferroni com mais sorteios, em lotes para caber na memória. Gerador próprio:
    não consome o sorteio da análise primária."""
    rng = np.random.default_rng(semente)
    dias = o.groupby(o["entrada"].dt.floor("D"))["liquido_bps"].agg(["sum", "count"])
    s, c = dias["sum"].to_numpy(), dias["count"].to_numpy()
    medias = np.concatenate([(s[i := rng.integers(0, len(dias), size=(lote, len(dias)))].sum(1) / c[i].sum(1))
                             for _ in range(sorteios // lote)])
    return float(np.quantile(medias, 0.05 / FAMILIA / 2))


def acima_da_base(liquido: float, base_bps: float | None, com_base: bool) -> bool:
    """Sem linha de base na hipótese, não há o que comparar. Com ela, base zero é um número como outro; base sem medição reprova."""
    if not com_base:
        return True
    return base_bps is not None and liquido > base_bps


def criterio(n: int, inferior: float, blocos_bps: list, atraso_bps: float | None, liquido: float, base_bps: float | None, com_base: bool) -> bool:
    positivos = sum(1 for b in blocos_bps if b is not None and b > 0)
    return bool(n >= MIN_N and inferior > 0 and positivos >= 3 and atraso_bps is not None and atraso_bps > 0
                and acima_da_base(liquido, base_bps, com_base))


def blocos(o: pd.DataFrame) -> list[float | None]:
    cortes = pd.date_range(INICIO, FIM, periods=5)
    return [float(b["liquido_bps"].mean()) if len(b := o[(o["entrada"] >= x) & (o["entrada"] < y)]) else None for x, y in zip(cortes[:-1], cortes[1:])]


def celula(sinal: pd.Series, v: pd.DataFrame, h: int, rng: np.random.Generator, base: pd.Series | None) -> dict:
    o = operar(sinal, v, h)
    if o.empty:
        return {"n": 0, "passa": False}
    atraso = operar(sinal, v, h, atraso_min=2)
    placebo = operar(pd.Series(np.roll(sinal.to_numpy(), PLACEBO_PASSOS), index=sinal.index), v, h)
    r = {"n": len(o), "acerto": float((o["bruto_bps"] > 0).mean()), "bruto_bps": float(o["bruto_bps"].mean()),
         "liquido_bps": float(o["liquido_bps"].mean()), **ic_por_dias(o, rng), "blocos_liquido_bps": blocos(o),
         "atraso_mais_1min_liquido_bps": float(atraso["liquido_bps"].mean()) if len(atraso) else None,
         "placebo_liquido_bps": float(placebo["liquido_bps"].mean()) if len(placebo) else None,
         "compras": int((o["direcao"] > 0).sum())}
    if base is not None:
        ob = operar(base, v, h)
        r["linha_de_base_liquido_bps"] = float(ob["liquido_bps"].mean()) if len(ob) else None
        r["linha_de_base_n"] = len(ob)
    r["passa"] = criterio(r["n"], r["ic_bonferroni"][0], r["blocos_liquido_bps"], r["atraso_mais_1min_liquido_bps"], r["liquido_bps"],
                          r.get("linha_de_base_liquido_bps"), base is not None)
    r["sensibilidade"] = sensibilidade(sinal, v, h, base, o, r)
    return r


def sensibilidade(sinal: pd.Series, v: pd.DataFrame, h: int, base: pd.Series | None, o: pd.DataFrame, r: dict) -> dict:
    """Adendo de 13/12/2026: relatado ao lado da primária, nunca a substitui."""
    com_base = base is not None
    s1 = {str(sem): limite_bonferroni(o, sem) for sem in (1, 2, 3)}
    passa_s1 = {sem: criterio(r["n"], lim, r["blocos_liquido_bps"], r["atraso_mais_1min_liquido_bps"], r["liquido_bps"],
                              r.get("linha_de_base_liquido_bps"), com_base) for sem, lim in s1.items()}
    # S2: entrada na abertura de t; o "+1 min" vira t+1; a linha de base também entra em t.
    o2 = operar(sinal, v, h, atraso_min=0)
    s2 = {"n": len(o2)}
    if len(o2):
        a2 = operar(sinal, v, h, atraso_min=1)
        b2 = operar(base, v, h, atraso_min=0) if com_base else None
        ic2 = ic_por_dias(o2, np.random.default_rng(20261213))
        s2 |= {"liquido_bps": float(o2["liquido_bps"].mean()), "bruto_bps": float(o2["bruto_bps"].mean()), "ic_bonferroni": ic2["ic_bonferroni"],
               "passa": criterio(len(o2), ic2["ic_bonferroni"][0], blocos(o2), float(a2["liquido_bps"].mean()) if len(a2) else None,
                                 float(o2["liquido_bps"].mean()), float(b2["liquido_bps"].mean()) if b2 is not None and len(b2) else None, com_base)}
    placebo = r["placebo_liquido_bps"]
    return {"S1_limite_bonferroni_200k": s1, "S1_passa": passa_s1, "S2_entrada_em_t": s2,
            "S3_passa_com_placebo": bool(r["passa"] and placebo is not None and r["liquido_bps"] > placebo)}


def main(pasta: Path, saida: Path) -> None:
    rng = np.random.default_rng(20261213)
    resultado = {"registro": "estudos/e9/registro_p1_posicionamento.json", "bloco": [str(INICIO.date()), str((FIM - pd.Timedelta(days=1)).date())],
                 "custo_bps": CUSTO_BPS, "familia": FAMILIA, "celulas": []}
    for ativo in ATIVOS:
        v = ler_klines(pasta / "klines_1m" / ativo)
        v = v[(v.index >= INICIO) & (v.index < FIM)]
        m = ler_metrics(pasta / "metrics" / ativo)
        imb = ler_profundidade(pasta / "bookDepth" / ativo)
        s = sinais(v, m, imb)
        resultado.setdefault("cobertura", {})[ativo] = {"velas": int(v["fechamento"].notna().sum()), "metrics": len(m), "fotos_livro": len(imb)}
        for hip in ("H-POS-1", "H-POS-2", "H-OI-1", "H-DEPTH-1"):
            for h in HORIZONTES:
                c = celula(s[hip], v, h, rng, s["base-OI"] if hip == "H-OI-1" else None)
                resultado["celulas"].append({"hipotese": hip, "ativo": ativo, "horizonte_min": h, **c})
                sens = c.get("sensibilidade", {})
                print(f"{hip:10} {ativo} {h:>2}m n={c['n']:>5} liq={c.get('liquido_bps', float('nan')):7.2f} "
                      f"bruto={c.get('bruto_bps', float('nan')):7.2f} ic_bonf={c.get('ic_bonferroni')} passa={c['passa']} "
                      f"S1={list(sens.get('S1_passa', {}).values())} S2={sens.get('S2_entrada_em_t', {}).get('passa')} "
                      f"S3={sens.get('S3_passa_com_placebo')}", flush=True)
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
