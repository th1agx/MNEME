"""P5: operações intraday com sinal em M5 e M15, futuros de BTC, ETH e SOL. Registro: estudos/e9/registro_p5_intraday.json.

Revisão independente dispensada pelo dono em 14/12/2026 (ver adendo). Só lê CSVs; nenhuma ordem, nenhuma chave.

    python estudos/e9/rodar_p5.py dados/binance_vision dados/e9/p5.json

Retornos somados sobre capital constante (sem juros compostos).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rodar_p3 as p3  # noqa: E402  (funding e proteção de período: nada de 2026-02 em diante é aberto)
import rodar_p4 as p4  # noqa: E402  (velas completas, bootstrap em blocos, resumo)

AVAL_INI = pd.Timestamp("2021-02-01", tz="UTC")
CONF_INI = pd.Timestamp("2024-12-01", tz="UTC")  # conferência já exposta
FIM = p3.FIM
ATIVOS = p3.ATIVOS
TAXA, SLIP, STOP_EXTRA, RISCO = p4.TAXA, p4.SLIP, p4.STOP_EXTRA, p4.RISCO
TFS = {"M5": 5, "M15": 15}
ESTRATEGIAS = {
    "S1_rompimento_apos_compressao": {"ativos": ATIVOS, "r": 3.0, "prazo": 480},
    "S2_captura_de_liquidez": {"ativos": ATIVOS, "r": 2.0, "prazo": 480},
    "S3_btc_lidera": {"ativos": ATIVOS[1:], "r": 2.0, "prazo": 240},
}
SESSOES = {"asia": ("Asia/Tokyo", "09:00"), "europa": ("Europe/London", "08:00"), "eua": ("America/New_York", "09:30")}
ATRASO = 1  # minutos
N_TESTES = len(ESTRATEGIAS) * len(TFS)
PLACEBOS = 200
MIN_OPS = 200
MINUTO = pd.Timedelta(minutes=1)


# --- dados -------------------------------------------------------------------------------------------------------------------

def ler_minutos(pasta: Path) -> pd.DataFrame:
    """Grade de 1 min sem buracos (minuto ausente: preço repetido, volume zero)."""
    partes = []
    for arq in p3._csvs(pasta):
        d = pd.read_csv(arq, header=None, usecols=[0, 1, 2, 3, 4, 5], names=["t", "abertura", "maxima", "minima", "fechamento", "volume"], dtype=str)
        partes.append(d[d["t"].str.isdigit()])
    d = pd.concat(partes)
    d.index = p3._tempo(d["t"])
    d = d.drop(columns="t").astype(float)
    d = d[~d.index.duplicated()].sort_index()
    d = d[d.index < FIM]
    g = d.reindex(pd.date_range(d.index[0], d.index[-1], freq="1min"))
    g["volume"] = g["volume"].fillna(0.0)
    g["fechamento"] = g["fechamento"].ffill()
    for c in ("abertura", "maxima", "minima"):
        g[c] = g[c].fillna(g["fechamento"])
    return g


def velas(m: pd.DataFrame, minutos: int) -> pd.DataFrame:
    """Velas completas; o índice é a HORA DE FECHAMENTO, quando a vela passa a ser conhecida."""
    r = m.resample(f"{minutos}min", origin="epoch")
    v = r.agg({"abertura": "first", "maxima": "max", "minima": "min", "fechamento": "last", "volume": "sum"})
    v = v[r.size() == minutos]
    v.index = v.index + pd.Timedelta(minutes=minutos)
    return v


def atr1h(m: pd.DataFrame, fechamentos: pd.DatetimeIndex) -> pd.Series:
    """ATR das 24 velas de 1 h completas até o fechamento da vela de sinal."""
    h = velas(m, 60)
    return p4.atr(h, 24).reindex(fechamentos, method="ffill")


def volume_forte(v: pd.DataFrame, minutos: int) -> pd.Series:
    n = 240 // minutos
    return v["volume"] > 1.5 * v["volume"].shift(1).rolling(n, min_periods=n).median()


# --- sinais ------------------------------------------------------------------------------------------------------------------
# Cada função devolve, só nas velas com sinal: lado (+1/-1) e stop (preço; NaN quando o stop é só a distância) e dist (distância mínima ou fixa).

def _sinais(idx: pd.DatetimeIndex, lado: np.ndarray, stop: np.ndarray, dist: np.ndarray) -> pd.DataFrame:
    s = pd.DataFrame({"lado": lado, "stop": stop, "dist": dist}, index=idx)
    return s[(s["lado"] != 0) & s["dist"].notna()]


def s1(v: pd.DataFrame, a: pd.Series, minutos: int) -> pd.DataFrame:
    n, dias20 = 120 // minutos, 20 * 1440 // minutos
    alta = v["maxima"].shift(1).rolling(n, min_periods=n).max()
    baixa = v["minima"].shift(1).rolling(n, min_periods=n).min()
    largura = (alta - baixa) / v["fechamento"].shift(1)
    # percentil 30 das caixas anteriores à atual
    corte = largura.shift(1).rolling(dias20, min_periods=dias20).quantile(0.30)
    ok = (largura <= corte) & volume_forte(v, minutos)
    lado = np.where(ok & (v["fechamento"] > alta), 1, np.where(ok & (v["fechamento"] < baixa), -1, 0))
    stop = np.where(lado > 0, baixa, alta)
    return _sinais(v.index, lado, stop, 0.5 * a.to_numpy())


def s2(v: pd.DataFrame, a: pd.Series, minutos: int) -> pd.DataFrame:
    dia = (v.index - pd.Timedelta(minutes=minutos)).floor("D")  # dia UTC da abertura da vela
    diario = v.groupby(dia).agg(maxima=("maxima", "max"), minima=("minima", "min"))
    diario = diario.reindex(pd.date_range(diario.index[0], diario.index[-1], freq="D")).shift(1)
    ant_max = diario["maxima"].reindex(dia).to_numpy()
    ant_min = diario["minima"].reindex(dia).to_numpy()
    passou_cima = pd.Series(v["maxima"].to_numpy() > ant_max, index=v.index)
    passou_baixo = pd.Series(v["minima"].to_numpy() < ant_min, index=v.index)
    primeira_cima = passou_cima & (passou_cima.astype(int).groupby(dia).cumsum() == 1)
    primeira_baixo = passou_baixo & (passou_baixo.astype(int).groupby(dia).cumsum() == 1)
    forte = volume_forte(v, minutos)
    venda = primeira_cima & (v["fechamento"] < ant_max) & forte
    compra = primeira_baixo & (v["fechamento"] > ant_min) & forte
    lado = np.where(compra & ~venda, 1, np.where(venda & ~compra, -1, 0))  # vela que varre os dois lados fica de fora
    stop = np.where(lado > 0, v["minima"] - 0.1 * a, v["maxima"] + 0.1 * a)
    return _sinais(v.index, lado, stop, 0.5 * a.to_numpy())


def s3(btc: pd.DataFrame, alt: pd.DataFrame, a_alt: pd.Series, minutos: int) -> pd.DataFrame:
    n = 5 * 1440 // minutos
    idx = btc.index.intersection(alt.index)
    rb = btc["fechamento"].pct_change().reindex(idx)
    ra = alt["fechamento"].pct_change().reindex(idx)
    pb, pa = rb.shift(1), ra.shift(1)
    dp = pb.rolling(n, min_periods=n).std()
    beta = pb.rolling(n, min_periods=n).cov(pa) / pb.rolling(n, min_periods=n).var()
    impulso = rb.abs() >= 3 * dp
    atrasado = ra * np.sign(rb) < 0.5 * beta * rb.abs()
    lado = np.where(impulso & atrasado, np.sign(rb.fillna(0.0)), 0)
    dist = 0.75 * a_alt.reindex(idx)
    return _sinais(idx, lado, np.full(len(idx), np.nan), dist.to_numpy())


# --- execução ----------------------------------------------------------------------------------------------------------------

class Precos:
    def __init__(self, m: pd.DataFrame, funding: pd.Series):
        self.idx = m.index
        self.ns = m.index.as_unit("ns").asi8
        self.o, self.h, self.l = (m[x].to_numpy(float) for x in ("abertura", "maxima", "minima"))
        self.funding = funding.reindex(m.index).fillna(0.0).to_numpy(float)


def operar(p: Precos, s: pd.DataFrame, r: float, prazo: int, slip: float, taxa: float = TAXA, atraso: int = ATRASO) -> pd.DataFrame:
    """Uma posição por vez. s é indexado pela hora de fechamento da vela de sinal. Devolve uma linha por operação."""
    n = len(p.o)
    fechou = s.index.as_unit("ns").asi8
    entradas = np.searchsorted(p.ns, fechou) + atraso
    ops = []
    livre = 0
    for k, e in enumerate(entradas):
        if e < livre or e >= n - 1 or s.index[k] < AVAL_INI:
            continue
        lado = int(s["lado"].iat[k])
        entrada = p.o[e]
        stop, minimo = s["stop"].iat[k], s["dist"].iat[k]
        if np.isfinite(stop):
            if lado * (entrada - stop) <= 0:  # o preço já passou do stop antes da entrada
                continue
            dist = max(lado * (entrada - stop), minimo)
        else:
            dist = minimo
        if not dist > 0:
            continue
        stop, alvo = entrada - lado * dist, entrada + lado * r * dist
        fim = min(e + prazo, n - 1)
        baixa, alta = p.l[e:fim], p.h[e:fim]
        bateu_stop = np.flatnonzero(baixa <= stop if lado > 0 else alta >= stop)
        bateu_alvo = np.flatnonzero(alta >= alvo if lado > 0 else baixa <= alvo)
        js = int(bateu_stop[0]) if len(bateu_stop) else n
        ja = int(bateu_alvo[0]) if len(bateu_alvo) else n
        extra = 0.0
        if js <= ja and js < n:  # empate na mesma vela: vale o stop
            x, motivo, extra = e + js, "stop", STOP_EXTRA
            saida = min(stop, p.o[x]) if lado > 0 else max(stop, p.o[x])
        elif ja < n:
            x, motivo, saida = e + ja, "alvo", alvo
        else:
            x, motivo, saida = fim, "tempo", p.o[fim]
        # funding de quem estava posicionado na marca: depois da entrada e até a saída
        fund = lado * float(np.dot(p.funding[e + 1 : x + 1], p.o[e + 1 : x + 1])) / entrada
        ret = lado * (saida - entrada) / entrada - (taxa + slip) - (taxa + slip + extra) * saida / entrada - fund
        peso = min(1.0, RISCO / (dist / entrada))
        ops.append((p.idx[e], p.idx[x], s.index[k], lado, motivo, ret, ret / (dist / entrada), peso * ret))
        livre = x if motivo == "tempo" else x + 1
    return pd.DataFrame(ops, columns=["entrada", "saida", "sinal", "lado", "motivo", "ret", "r", "pnl"])


def deslocar(s: pd.DataFrame, referencia: pd.Series, dias: int, inicio: pd.Timestamp, total_dias: int) -> pd.DataFrame:
    """Placebo: o sinal vai para outro dia, na mesma hora (circular). O stop mantém a distância relativa ao preço."""
    base = (s.index - inicio)
    novo = inicio + pd.to_timedelta((base.total_seconds() + dias * 86400) % (total_dias * 86400), unit="s")
    antes = referencia.reindex(s.index).to_numpy(float)
    depois = referencia.reindex(novo).to_numpy(float)
    out = pd.DataFrame({"lado": s["lado"].to_numpy(), "stop": s["stop"].to_numpy() / antes * depois, "dist": s["dist"].to_numpy() / antes * depois}, index=novo)
    return out[np.isfinite(depois)].sort_index()


def na_sessao(sinal: pd.DatetimeIndex) -> np.ndarray:
    """Nome da sessão cuja abertura aconteceu até 60 min antes do fechamento da vela de sinal; 'fora' nas demais."""
    nome = np.full(len(sinal), "fora", dtype=object)
    for sessao, (fuso, hora) in SESSOES.items():
        local = sinal.tz_convert(fuso)
        h, mi = map(int, hora.split(":"))
        desde = local.hour * 60 + local.minute - (h * 60 + mi)
        nome[(desde > 0) & (desde <= 60) & (local.day_of_week < 5)] = sessao
    return nome


# --- medidas -----------------------------------------------------------------------------------------------------------------

def diario(ops: pd.DataFrame) -> pd.Series:
    """Retorno por dia de saída, sobre o capital da perna."""
    dias = pd.date_range(AVAL_INI, FIM - pd.Timedelta(days=1), freq="D")
    if not len(ops):
        return pd.Series(0.0, index=dias)
    return ops.groupby(ops["saida"].dt.floor("D"))["pnl"].sum().reindex(dias, fill_value=0.0)


def carteira(por_ativo: dict[str, pd.DataFrame]) -> pd.Series:
    return pd.DataFrame({a: diario(o) for a, o in por_ativo.items()}).mean(axis=1)


def medidas_ops(ops: pd.DataFrame) -> dict:
    if not len(ops):
        return {"n": 0}
    g, p = ops["ret"][ops["ret"] > 0], ops["ret"][ops["ret"] <= 0]
    return {"n": int(len(ops)), "bps_por_operacao": float(ops["ret"].mean() * 1e4), "r_por_operacao": float(ops["r"].mean()),
            "acerto": float((ops["ret"] > 0).mean()), "ganho_medio_sobre_perda_media": float(g.mean() / -p.mean()) if len(g) and len(p) else None}


def veredito(m: dict) -> str:
    """Critérios do registro, na ordem."""
    if m["operacoes_dev"] < MIN_OPS:
        return "amostra_insuficiente"
    estavel = (m["conferencia_total"] > 0 and m["ativos_positivos"] >= max(2, m["ativos"] - 1) and m["anos_positivos"] >= 3
               and m["custo_2x_total"] > 0 and m["atraso_2min_total"] > 0)
    if estavel and m["ic_dev"][0] > 0 and m["percentil_placebo"] > 95:
        return "candidata"
    if estavel and m["dev_total"] > 0:
        return "inconclusiva_promissora"
    return "sem_vantagem_medida"


def avaliar(precos: dict[str, Precos], sinais: dict[str, pd.DataFrame], nome: str, tf: str, referencia: dict[str, pd.Series],
            rng: np.random.Generator, placebos: int = PLACEBOS) -> dict:
    cfg = ESTRATEGIAS[nome]

    def rodar(mult: float = 1.0, atraso: int = ATRASO, sin: dict | None = None) -> dict[str, pd.DataFrame]:
        return {a: operar(precos[a], (sin or sinais)[a], cfg["r"], cfg["prazo"], SLIP[a] * mult, TAXA * mult, atraso) for a in cfg["ativos"]}

    base = rodar()
    ops = pd.concat([o.assign(ativo=a) for a, o in base.items()], ignore_index=True)
    cart = carteira(base)
    dev, conf = cart[cart.index < CONF_INI], cart[cart.index >= CONF_INI]
    ops_dev = ops[ops["saida"] < CONF_INI]
    total_dias = (FIM - AVAL_INI).days

    nulos = []
    for _ in range(placebos):
        dias = int(rng.integers(30, max(31, total_dias - 30)))
        nulo = {a: deslocar(sinais[a][sinais[a].index >= AVAL_INI], referencia[a], dias, AVAL_INI, total_dias) for a in cfg["ativos"]}
        c = carteira(rodar(sin=nulo))
        nulos.append(float(c[c.index < CONF_INI].sum()))

    por_ativo = {a: float(diario(o).loc[:CONF_INI - MINUTO].sum()) for a, o in base.items()}
    anos = {str(a): float(dev[dev.index.year == a].sum()) for a in (2021, 2022, 2023, 2024)}
    quebra = lambda col: {str(k): medidas_ops(g) for k, g in ops.groupby(col)} if len(ops) else {}
    ops["sessao"] = na_sessao(pd.DatetimeIndex(ops["sinal"])) if len(ops) else []
    m = {
        "estrategia": nome, "tf": tf, "operacoes": medidas_ops(ops), "operacoes_dev": int(len(ops_dev)),
        "desenvolvimento": p4.resumo(dev), "conferencia_ja_exposta": p4.resumo(conf), "tudo": p4.resumo(cart),
        "ic_dev": p4.ic_blocos(dev.to_numpy(), rng, 0.05 / N_TESTES), "por_ativo_dev": por_ativo, "por_ano_dev": anos,
        "por_ativo": quebra("ativo"), "por_lado": quebra("lado"), "por_motivo": quebra("motivo"), "por_sessao": quebra("sessao"),
        "placebo": {"n": len(nulos), "mediana": float(np.median(nulos)) if nulos else None, "p95": float(np.quantile(nulos, 0.95)) if nulos else None},
        "percentil_placebo": float(100 * np.mean(np.array(nulos) < dev.sum())) if nulos else 0.0,
    }
    if ATIVOS[0] in referencia:
        btc = referencia[ATIVOS[0]].resample("D").last()
        acima = (btc > btc.rolling(200, min_periods=200).mean()).shift(1, fill_value=False).reindex(cart.index, fill_value=False).to_numpy(bool)
        m["regime"] = {"btc_acima_da_media_200d": p4.resumo(cart[acima]), "btc_abaixo": p4.resumo(cart[~acima])}
    atrasos = {d: carteira(rodar(atraso=d)) for d in (0, 2)}
    m["por_atraso_min"] = {"0": p4.resumo(atrasos[0]), "1": p4.resumo(cart), "2": p4.resumo(atrasos[2])}
    m |= {"conferencia_total": float(conf.sum()), "dev_total": float(dev.sum()), "ativos": len(cfg["ativos"]),
          "ativos_positivos": sum(v > 0 for v in por_ativo.values()), "anos_positivos": sum(v > 0 for v in anos.values()),
          "custo_2x_total": float(carteira(rodar(mult=2.0)).sum()), "atraso_2min_total": float(atrasos[2].sum())}
    m["veredito"] = veredito(m)
    return m


def gerar_sinais(minutos_: dict[str, pd.DataFrame], tf: str) -> dict[str, dict[str, pd.DataFrame]]:
    n = TFS[tf]
    v = {a: velas(m, n) for a, m in minutos_.items()}
    a_ = {a: atr1h(m, v[a].index) for a, m in minutos_.items()}
    return {
        "S1_rompimento_apos_compressao": {a: s1(v[a], a_[a], n) for a in ATIVOS},
        "S2_captura_de_liquidez": {a: s2(v[a], a_[a], n) for a in ATIVOS},
        "S3_btc_lidera": {a: s3(v[ATIVOS[0]], v[a], a_[a], n) for a in ATIVOS[1:]},
    }


def main(raiz: Path, destino: Path) -> None:
    rng = np.random.default_rng(20261214)
    minutos_ = {a: ler_minutos(raiz / "klines_1m" / a) for a in ATIVOS}
    precos = {a: Precos(minutos_[a], p3.ler_funding(raiz / "carry" / "funding" / a)) for a in ATIVOS}
    res = {}
    for tf in TFS:
        sinais = gerar_sinais(minutos_, tf)
        # preço de referência do placebo: o último conhecido no fechamento de cada vela
        referencia = {a: velas(minutos_[a], TFS[tf])["fechamento"] for a in ATIVOS}
        for nome in ESTRATEGIAS:
            res[f"{nome}|{tf}"] = avaliar(precos, sinais[nome], nome, tf, referencia, rng)
            print(nome, tf, "ok", flush=True)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps({"registro": "estudos/e9/registro_p5_intraday.json", "n_testes": N_TESTES, "resultados": res},
                                  ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
