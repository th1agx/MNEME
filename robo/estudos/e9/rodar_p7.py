"""P7: sinais CALL/PUT do estilo dos grupos (M1 e M5) em BTC, ETH e SOL, e a gestão de banca do registro. Registro: registro_p7_sinais_m1m5.json.

Só lê velas de 1 minuto já baixadas; nenhuma ordem, nenhuma chave. Nada de 2026-02-01 em diante é aberto.

    uv run python estudos/e9/rodar_p7.py   # dados/e9/p7.json
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mneme.laboratorio.registro import Registro, impressao_dos_dados  # noqa: E402
from mneme.laboratorio.robustez import intervalo_por_dias  # noqa: E402
from mneme.laboratorio.validacao import empate, holm, intervalo_wilson, p_acima_de  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
VELAS = RAIZ / "dados" / "binance_vision" / "klines_1m"
ATIVOS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
LEITURA_INI = pd.Timestamp("2021-07-01", tz="UTC")
AVAL_INI = pd.Timestamp("2021-08-01", tz="UTC")
OOS_INI = pd.Timestamp("2025-01-01", tz="UTC")
FIM = pd.Timestamp("2026-02-01", tz="UTC")
PAYOUT, PAYOUT_BAIXO = 0.85, 0.80
EMPATE = empate(PAYOUT)
PLACEBOS = 200
BANCA, ENTRADA, MAX_ENTRADAS, HORA_INICIO = 100.0, 10.0, 10, 12


# --- sinais ------------------------------------------------------------------------------------------------------------------

def _cor(v: pd.DataFrame) -> pd.Series:
    return np.sign(v["fechamento"] - v["abertura"])


def _existentes(s: pd.Series, v: pd.DataFrame) -> pd.Series:
    """Só sinais cuja vela de expiração existe nos dados."""
    s = s[s.index.isin(v.index)]
    return s.astype(int)


def sinais_mhi(v: pd.DataFrame, maioria: bool) -> pd.Series:
    """Cores das 3 últimas velas de 1 minuto de cada bloco de 5; aposta na minoria (ou maioria) na 1ª vela do bloco seguinte."""
    cor = _cor(v)
    fim_bloco = v.index[v.index.minute % 5 == 4]
    um = pd.Timedelta(minutes=1)
    c = np.column_stack([cor.reindex(fim_bloco - k * um).to_numpy() for k in (2, 1, 0)])
    ok = ~np.isnan(c).any(axis=1) & (c != 0).all(axis=1)
    soma = np.sign(c[ok].sum(axis=1))
    s = pd.Series(soma if maioria else -soma, index=fim_bloco[ok] + um)
    return _existentes(s, v)


def velas_5m(v: pd.DataFrame) -> pd.DataFrame:
    g = v.resample("5min", label="left", closed="left")
    v5 = pd.DataFrame({"abertura": g["abertura"].first(), "maxima": g["maxima"].max(), "minima": g["minima"].min(),
                       "fechamento": g["fechamento"].last(), "n": g["fechamento"].count()})
    return v5[v5["n"] == 5].drop(columns="n")


def sinais_reversao3(v5: pd.DataFrame) -> pd.Series:
    cor = _cor(v5)
    cinco = pd.Timedelta(minutes=5)
    a, b = cor.reindex(v5.index - cinco).to_numpy(), cor.reindex(v5.index - 2 * cinco).to_numpy()
    tres = (cor.to_numpy() != 0) & (cor.to_numpy() == a) & (a == b)
    s = pd.Series(-cor.to_numpy()[tres], index=v5.index[tres] + cinco)
    return _existentes(s, v5)


def sinais_continuacao(v5: pd.DataFrame) -> pd.Series:
    corpo = (v5["fechamento"] - v5["abertura"]).abs()
    amplitude = v5["maxima"] - v5["minima"]
    mediana = amplitude.rolling(20, min_periods=20).median().shift(1)
    forte = (corpo >= 0.7 * amplitude) & (amplitude > mediana) & (corpo > 0)
    s = pd.Series(_cor(v5)[forte].to_numpy(), index=v5.index[forte] + pd.Timedelta(minutes=5))
    return _existentes(s, v5)


# --- apuração e gestão -------------------------------------------------------------------------------------------------------

def apurar(v: pd.DataFrame, s: pd.Series, atraso: int = 0) -> pd.DataFrame:
    """Resultado de cada sinal na vela indicada (ou `atraso` velas depois). Vela neutra devolve a entrada e sai da conta."""
    pos = v.index.get_indexer(s.index) + atraso
    ok = (pos >= 0) & (pos < len(v))
    cor = _cor(v).to_numpy()[pos[ok]]
    direcao = s.to_numpy()[ok]
    r = pd.DataFrame({"direcao": direcao, "cor": cor}, index=s.index[ok])
    r = r[r["cor"] != 0]
    r["ganhou"] = (r["direcao"] == r["cor"]).astype(float)
    return r


def gerir(r: pd.DataFrame, regra: str, payout: float = PAYOUT) -> pd.DataFrame:
    """Banca de 100, entrada fixa de 10, a partir das 12:00 UTC. G1 para no verde ou com 3 perdas seguidas; G2 com +20% ou -30%."""
    r = r[r.index.hour >= HORA_INICIO].sort_index(kind="stable")
    banca, linhas = BANCA, []
    for dia, grupo in r.groupby(r.index.floor("D")):
        inicio, resultado, entradas, perdas = banca, 0.0, 0, 0
        for ganhou in grupo["ganhou"].to_numpy():
            if banca < ENTRADA or entradas >= MAX_ENTRADAS:
                break
            delta = ENTRADA * payout if ganhou else -ENTRADA
            banca += delta
            resultado += delta
            entradas += 1
            perdas = 0 if ganhou else perdas + 1
            if regra == "G1" and (resultado > 0 or perdas >= 3):
                break
            if regra == "G2" and (resultado >= 0.2 * inicio or resultado <= -0.3 * inicio):
                break
        linhas.append({"dia": dia, "entradas": entradas, "resultado": resultado, "banca": banca})
    return pd.DataFrame(linhas).set_index("dia") if linhas else pd.DataFrame(columns=["entradas", "resultado", "banca"])


def resumo_gestao(d: pd.DataFrame) -> dict:
    operou = d[d["entradas"] > 0]
    curva = pd.concat([pd.Series([BANCA]), d["banca"].reset_index(drop=True)])
    zerou = d.index[d["banca"] < ENTRADA]
    return {"dias_operados": int(len(operou)), "dias_verdes": float((operou["resultado"] > 0).mean()) if len(operou) else None,
            "media_dia_verde": float(operou.loc[operou["resultado"] > 0, "resultado"].mean()) if len(operou) else None,
            "media_dia_vermelho": float(operou.loc[operou["resultado"] < 0, "resultado"].mean()) if len(operou) else None,
            "banca_final": float(d["banca"].iloc[-1]) if len(d) else BANCA, "maior_queda": float((curva.cummax() - curva).max()),
            "sem_banca_desde": str(zerou[0].date()) if len(zerou) else None,
            "dias_ate_zerar": int((d.index < zerou[0]).sum()) if len(zerou) else None}


def veredito(m: dict) -> str:
    acima = m["oos"] > EMPATE and m["periodos_acima"] >= 3 and m["atraso"] > EMPATE
    if m["p_holm"] < 0.05 and acima and m["percentil_placebo"] > 95:
        return "candidata"
    if m["dev"] > EMPATE and m["oos"] > EMPATE:
        return "inconclusiva"
    return "sem_vantagem_medida"


# --- execução ----------------------------------------------------------------------------------------------------------------

def ler(ativo: str) -> pd.DataFrame:
    partes = []
    for arq in sorted((VELAS / ativo).glob("*.csv")):
        mes = pd.Timestamp(arq.stem[-7:], tz="UTC")
        if LEITURA_INI <= mes < FIM:
            d = pd.read_csv(arq, header=None, usecols=[0, 1, 2, 3, 4], names=["t", "abertura", "maxima", "minima", "fechamento"], dtype=str)
            partes.append(d[d["t"].str.isdigit()])
    d = pd.concat(partes)
    d.index = pd.to_datetime(d.pop("t").astype("int64"), unit="ms", utc=True)
    d = d.astype(float)
    return d[~d.index.duplicated()].sort_index()


def _periodo(r: pd.DataFrame) -> pd.DataFrame:
    return r[(r.index >= AVAL_INI) & (r.index < FIM)]


def _acerto(r: pd.DataFrame) -> float:
    return float(r["ganhou"].mean()) if len(r) else float("nan")


def medir_ativo(ativo: str) -> tuple[str, dict, dict, str]:
    rng = np.random.default_rng({"BTCUSDT": 1, "ETHUSDT": 2, "SOLUSDT": 3}[ativo])
    v = ler(ativo)
    v5 = velas_5m(v)
    fontes = {"S1_mhi_minoria_m1": (v, sinais_mhi(v, False)), "S2_mhi_maioria_m1": (v, sinais_mhi(v, True)),
              "S3_reversao_tres_m5": (v5, sinais_reversao3(v5)), "S4_continuacao_forte_m5": (v5, sinais_continuacao(v5))}
    s1 = fontes["S1_mhi_minoria_m1"][1]
    fontes["S0_moeda"] = (v, pd.Series(rng.choice([-1, 1], len(s1)), index=s1.index))
    celulas, apuradas = {}, {}
    for nome, (base, s) in fontes.items():
        r = _periodo(apurar(base, s))
        apuradas[nome] = r
        if nome == "S0_moeda":
            continue
        dev, oos = r[r.index < OOS_INI], r[r.index >= OOS_INI]
        n, k = len(dev), int(dev["ganhou"].sum())
        cor = r["cor"].to_numpy()
        nulos = [float((rng.choice([-1, 1], len(cor)) == cor).mean()) for _ in range(PLACEBOS)]
        ano = np.minimum(r.index.year, 2025)
        periodos = {("2021-08/12" if a == 2021 else "2025-01/2026-01" if a == 2025 else str(a)): _acerto(r[ano == a]) for a in sorted(set(ano))}
        atrasado = _periodo(apurar(base, s, atraso=1))
        celulas[nome] = {"n_dev": n, "dev": k / n, "wilson_dev": intervalo_wilson(k, n), "p_dev": p_acima_de(k, n, EMPATE),
                         "ic_dias_dev": intervalo_por_dias(dev["ganhou"].to_numpy(), dev.index),
                         "n_oos": len(oos), "oos": _acerto(oos), "periodos": periodos,
                         "periodos_acima": sum(x > EMPATE for x in periodos.values()),
                         "atraso": _acerto(atrasado), "percentil_placebo": float(100 * np.mean(np.array(nulos) < _acerto(r))),
                         "placebo_p95": float(np.quantile(nulos, 0.95)), "acima_do_empate_com_80": _acerto(r) > empate(PAYOUT_BAIXO),
                         "sinais_por_dia": len(r) / max(1, r.index.floor("D").nunique())}
    impressao = impressao_dos_dados(v)
    return ativo, celulas, {k: r.assign(ativo=ativo) for k, r in apuradas.items()}, impressao


def main() -> None:
    with ProcessPoolExecutor(3) as ex:
        saidas = list(ex.map(medir_ativo, ATIVOS))
    celulas = {f"{nome}|{ativo}": m for ativo, c, _, _ in saidas for nome, m in c.items()}
    chaves = list(celulas)
    for chave, p in zip(chaves, holm([celulas[c]["p_dev"] for c in chaves])):
        celulas[chave]["p_holm"] = p
        celulas[chave]["veredito"] = veredito(celulas[chave])
    gestao = {}
    for nome in ("S0_moeda", "S1_mhi_minoria_m1", "S2_mhi_maioria_m1", "S3_reversao_tres_m5", "S4_continuacao_forte_m5"):
        juntos = pd.concat([a[nome] for _, _, a, _ in saidas]).sort_index(kind="stable")
        gestao[nome] = {"acerto_todos": _acerto(juntos), "n": len(juntos),
                        **{regra: resumo_gestao(gerir(juntos, regra)) for regra in ("G1", "G2")}}
    registro = Registro(RAIZ / "dados" / "e9" / "experimentos.jsonl")
    for ativo, c, _, impressao in saidas:
        for nome in c:
            m = celulas[f"{nome}|{ativo}"]
            registro.anotar("P7", f"{nome}|{ativo}", {"registro": "estudos/e9/registro_p7_sinais_m1m5.json", "payout": PAYOUT}, impressao,
                            {k: m[k] for k in ("veredito", "dev", "oos", "p_holm", "atraso", "percentil_placebo")})
    destino = RAIZ / "dados" / "e9" / "p7.json"
    destino.write_text(json.dumps({"registro": "estudos/e9/registro_p7_sinais_m1m5.json", "empate": EMPATE, "n_testes": len(chaves),
                                   "celulas": celulas, "gestao": gestao}, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    for chave, m in celulas.items():
        print(f"{chave}: {m['veredito']} dev {m['dev']:.4f} oos {m['oos']:.4f} n {m['n_dev']}")


if __name__ == "__main__":
    main()
