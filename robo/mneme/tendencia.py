"""Tendência de 4 h ao vivo, em simulado: a regra F1 momentum do P4, sem ordens e sem chave. Registro: estudos/e9/registro_s1_tendencia_4h.json.

A cada hora baixa as velas públicas, refaz a conta desde o início do teste e anota o que é novo num diário que só cresce. Os
parâmetros vêm todos do registro. Se o computador ficar desligado, a operação aparece depois, marcada como atrasada.

    python -m mneme.tendencia uma <registro.json> <pasta de saída>
"""

from __future__ import annotations

import json
import sqlite3
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

API = "https://fapi.binance.com/fapi/v1"
HORA = pd.Timedelta(hours=1)
TOLERANCIA = pd.Timedelta(minutes=15)
AQUECIMENTO = pd.Timedelta(days=45)  # 180 velas de 4 h mais o ATR, com folga


# --- dados públicos ----------------------------------------------------------------------------------------------------------

def _paginas(http: httpx.Client, caminho: str, par: str, desde: pd.Timestamp, limite: int, tempo) -> list:
    saida, inicio = [], int(desde.timestamp() * 1000)
    while True:
        for tentativa in range(4):
            try:
                r = http.get(f"{API}/{caminho}", params={"symbol": par, "startTime": inicio, "limit": limite} | ({"interval": "1h"} if caminho == "klines" else {}))
                r.raise_for_status()
                break
            except httpx.HTTPError:
                if tentativa == 3:
                    raise
                time.sleep(3 * (tentativa + 1))
        pagina = r.json()
        saida += pagina
        if len(pagina) < limite:
            return saida
        inicio = int(tempo(pagina[-1])) + 1


def para_grade(linhas: list) -> pd.DataFrame:
    """Velas de 1 h sem buracos. Hora sem negociação: preço repetido e volume zero."""
    d = pd.DataFrame([l[:6] for l in linhas], columns=["t", "abertura", "maxima", "minima", "fechamento", "volume"]).astype(float)
    d.index = pd.to_datetime(d.pop("t"), unit="ms", utc=True)
    d = d[~d.index.duplicated(keep="last")].sort_index()
    g = d.reindex(pd.date_range(d.index[0], d.index[-1], freq="1h"))
    g["volume"] = g["volume"].fillna(0.0)
    g["fechamento"] = g["fechamento"].ffill()
    for c in ("abertura", "maxima", "minima"):
        g[c] = g[c].fillna(g["fechamento"])
    return g


def conferir_frescor(h: pd.DataFrame, agora: pd.Timestamp) -> None:
    if h.index[-1] < agora.floor("h") - HORA:
        raise RuntimeError(f"velas velhas: a última é de {h.index[-1]}")


def baixar(pares: list[str], desde: pd.Timestamp, agora: pd.Timestamp) -> tuple[dict, dict]:
    horas, funding = {}, {}
    with httpx.Client(timeout=20) as http:
        for par in pares:
            horas[par] = para_grade(_paginas(http, "klines", par, desde, 1500, lambda l: l[0]))
            conferir_frescor(horas[par], agora)
            f = _paginas(http, "fundingRate", par, desde, 1000, lambda l: l["fundingTime"])
            s = pd.Series([float(x["fundingRate"]) for x in f], pd.to_datetime([x["fundingTime"] for x in f], unit="ms", utc=True).floor("h"), dtype=float)
            funding[par] = s[~s.index.duplicated()]
    return horas, funding


# --- regra (a mesma do P4: F1_momentum) ---------------------------------------------------------------------------------------

def _sinais(h: pd.DataFrame, agora: pd.Timestamp, grade: pd.DatetimeIndex, janela: int, reg: dict) -> dict[str, np.ndarray]:
    """Só velas de 4 h completas. O sinal aparece na hora em que a vela já fechou."""
    completas = h[h.index + HORA <= agora]
    r = completas.resample("4h", origin="epoch")
    v = r.agg({"maxima": "max", "minima": "min", "fechamento": "last"})[r.size() == 4]
    c, antes = v["fechamento"], v["fechamento"].shift(1)
    tr = pd.concat([v["maxima"] - v["minima"], (v["maxima"] - antes).abs(), (v["minima"] - antes).abs()], axis=1).max(axis=1)
    a = tr.rolling(reg["atr_velas"], min_periods=reg["atr_velas"]).mean()
    s = np.sign(c - c.shift(janela))
    mudou = (s != s.shift(1)) & s.shift(1).notna() & a.notna()
    t = pd.DataFrame({"sobe": mudou & (s > 0), "desce": mudou & (s < 0), "stop_c": c - reg["stop_atr"] * a, "stop_v": c + reg["stop_atr"] * a})
    t.index = t.index + pd.Timedelta(hours=4)
    t = t.reindex(grade)
    return {k: (t[k].eq(True).to_numpy() if k in ("sobe", "desce") else t[k].to_numpy(float)) for k in t}


def _perna(h: pd.DataFrame, funding: np.ndarray, s: dict, primeira: int, trilha: dict, slip: float, reg: dict) -> tuple[np.ndarray, list[dict]]:
    """`h` termina com uma hora fictícia no preço atual, só para marcar o que está aberto. Devolve o retorno por hora e as operações."""
    o, mx, mn, c = (h[k].to_numpy(float) for k in ("abertura", "maxima", "minima", "fechamento"))
    n, custo = len(o), trilha["taxa"] + slip
    pnl, ops, livre = np.zeros(n), [], primeira
    entra = s["sobe"] | s["desce"] if trilha["vende"] else s["sobe"]
    saidas = {1: np.flatnonzero(s["desce"][:n - 1]), -1: np.flatnonzero(s["sobe"][:n - 1])}
    for e in np.flatnonzero(entra):
        if e < livre or e >= n - 1:
            continue
        lado = 1 if s["sobe"][e] else -1
        stop, entrada = s["stop_c" if lado > 0 else "stop_v"][e], o[e]
        if not np.isfinite(stop) or lado * (entrada - stop) <= 0:
            continue
        peso = min(reg["exposicao_maxima_por_perna"], reg["risco_por_perna"] / (lado * (entrada - stop) / entrada))
        k = np.searchsorted(saidas[lado], e + 1)
        js = int(saidas[lado][k]) if k < len(saidas[lado]) else n
        fim = min(js, n - 2)
        tocou = np.flatnonzero(mn[e:fim + 1] <= stop if lado > 0 else mx[e:fim + 1] >= stop)
        jt = e + int(tocou[0]) if len(tocou) else n
        if js <= jt and js < n:
            x, saida, extra, motivo = js, o[js], 0.0, "sinal"
        elif jt < n:
            x, extra, motivo = jt, reg["stop_extra"], "stop"
            saida = min(stop, o[jt]) if lado > 0 else max(stop, o[jt])
        else:
            x, saida, extra, motivo = n - 1, c[n - 1], 0.0, None
        aberta = motivo is None
        r = lado * np.diff(np.r_[entrada, c[e:x], saida]) / entrada
        r[0] -= custo
        if not aberta:
            r[-1] -= (custo + extra) * saida / entrada
        r[1:] -= lado * funding[e + 1:x + 1] * o[e + 1:x + 1] / entrada
        pnl[e:x + 1] += peso * r
        ops.append({"entrada_em": h.index[e], "saida_em": pd.NaT if aberta else h.index[x], "lado": lado, "entrada": entrada,
                    "saida": np.nan if aberta else saida, "stop": stop, "peso": peso, "retorno": float(peso * r.sum()), "motivo": motivo, "aberta": aberta})
        if aberta:
            break
        livre = x + 1 if motivo == "stop" else x
    return pnl, ops


@dataclass
class Resultado:
    operacoes: pd.DataFrame  # retorno sobre o capital da perna; cada perna é 1/n do saldo
    saldo: pd.Series  # retorno acumulado da carteira, por hora, desde o início
    pernas: int


COLUNAS = ["par", "janela", "entrada_em", "saida_em", "lado", "entrada", "saida", "stop", "peso", "retorno", "motivo", "aberta"]


def simular(horas: dict[str, pd.DataFrame], funding: dict[str, pd.Series], reg: dict, trilha: str, agora: pd.Timestamp) -> Resultado:
    inicio, t = pd.Timestamp(reg["inicio"]), reg["trilhas"][trilha]
    ops, pernas = [], []
    for par in reg["pares"]:
        h = horas[par]
        ultimo = h["fechamento"].iloc[-1]
        extra = pd.DataFrame({k: ultimo for k in ("abertura", "maxima", "minima", "fechamento")} | {"volume": 0.0}, [h.index[-1] + HORA])
        g = pd.concat([h, extra])
        f = funding[par].reindex(g.index).fillna(0.0).to_numpy(float) if t["funding"] else np.zeros(len(g))
        for janela in reg["janelas"]:
            pnl, o = _perna(g, f, _sinais(h, agora, g.index, janela, reg), int(g.index.searchsorted(inicio)), t, t["slippage"][par], reg)
            pernas.append(pd.Series(pnl[:-1], h.index))
            ops += [{"par": par, "janela": janela} | x for x in o]
    soma = pd.DataFrame(dict(enumerate(pernas))).fillna(0.0).mean(axis=1)
    saldo = soma[soma.index >= inicio].cumsum()
    op = pd.DataFrame(ops, columns=COLUNAS)
    op["saida_em"] = pd.to_datetime(op["saida_em"], utc=True)
    return Resultado(op.sort_values(["entrada_em", "par", "janela"], ignore_index=True), saldo, len(pernas))


# --- regra de continuar ou parar ------------------------------------------------------------------------------------------------

def queda(saldo: pd.Series) -> pd.Series:
    return saldo.cummax().clip(lower=0) - saldo


def situacao(saldo: pd.Series, reg: dict, agora: pd.Timestamp) -> dict:
    exame = pd.Timestamp(reg["exame"])
    ate = saldo[saldo.index <= exame]
    q = queda(ate)
    base = {"queda_atual": float(q.iloc[-1]) if len(q) else 0.0, "maior_queda": float(q.max()) if len(q) else 0.0, "dias_restantes": max(0, (exame - agora).days)}
    if (q >= reg["queda_maxima"]).any():
        return base | {"estado": "morreu", "motivo": "perdeu 10% desde o topo", "quando": str(q.index[(q >= reg["queda_maxima"]).to_numpy()][0])}
    if agora >= exame:
        if not len(ate) or ate.iloc[-1] <= 0:
            return base | {"estado": "morreu", "motivo": "estava no prejuízo no dia do exame", "quando": reg["exame"]}
        return base | {"estado": "decisao_do_dono", "motivo": "chegou ao exame no lucro", "quando": reg["exame"]}
    return base | {"estado": "continua", "motivo": "", "quando": ""}


# --- diário: só acrescenta ------------------------------------------------------------------------------------------------------

class Diario:
    def __init__(self, caminho: Path | str):
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(caminho)
        self.db.executescript("""
            create table if not exists eventos (trilha text, par text, janela int, entrada_em text, tipo text, quando text, lado int, preco real, stop real,
                peso real, retorno real, motivo text, preco_na_hora real, visto_em text, atrasada int, primary key (trilha, par, janela, entrada_em, tipo));
            create table if not exists saldos (trilha text, visto_em text, saldo real, primary key (trilha, visto_em));
            create table if not exists divergencias (trilha text, par text, janela int, entrada_em text, tipo text, antes real, depois real, visto_em text,
                primary key (trilha, par, janela, entrada_em, tipo));""")

    def gravar(self, trilha: str, r: Resultado, agora: pd.Timestamp, precos: dict[str, float] | None = None) -> int:
        novos = 0
        with self.db:
            for o in r.operacoes.itertuples():
                for tipo, quando, preco in (("entrada", o.entrada_em, o.entrada), ("saida", o.saida_em, o.saida)):
                    if pd.isna(quando):
                        continue
                    chave = (trilha, o.par, int(o.janela), str(o.entrada_em), tipo)
                    antes = self.db.execute("select preco from eventos where trilha=? and par=? and janela=? and entrada_em=? and tipo=?", chave).fetchone()
                    if antes:
                        if abs(antes[0] / preco - 1) > 1e-9:
                            self.db.execute("insert or ignore into divergencias values (?,?,?,?,?,?,?,?)", (*chave, antes[0], float(preco), str(agora)))
                        continue
                    conhecida = quando + HORA if tipo == "saida" and o.motivo == "stop" else quando  # o stop acontece no meio da hora
                    self.db.execute("insert into eventos values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                        *chave, str(quando), int(o.lado), float(preco), float(o.stop), float(o.peso), float(o.retorno) if tipo == "saida" else None,
                        o.motivo if tipo == "saida" else None, (precos or {}).get(o.par), str(agora), int(agora - conhecida > TOLERANCIA)))
                    novos += 1
            self.db.execute("insert or replace into saldos values (?,?,?)", (trilha, str(agora), float(r.saldo.iloc[-1]) if len(r.saldo) else 0.0))
        return novos

    def eventos(self, trilha: str) -> pd.DataFrame:
        return pd.read_sql("select * from eventos where trilha=? order by quando, par, janela", self.db, params=(trilha,))

    def divergencias(self) -> int:
        return self.db.execute("select count(*) from divergencias").fetchone()[0]


# --- uma rodada ----------------------------------------------------------------------------------------------------------------

def horas_fechadas(saldo: pd.Series, agora: pd.Timestamp) -> pd.Series:
    """A regra de parar olha só horas encerradas: o preço da hora em formação ainda pode voltar."""
    return saldo[saldo.index + HORA <= agora]


def rodada(horas: dict[str, pd.DataFrame], funding: dict[str, pd.Series], reg: dict, agora: pd.Timestamp, saida: Path) -> dict:
    from .tendencia_painel import escrever
    horas = {p: h[h.index <= agora] for p, h in horas.items()}
    res = {k: simular(horas, funding, reg, k, agora) for k in reg["trilhas"]}
    estado = situacao(horas_fechadas(res["principal"].saldo, agora), reg, agora)
    ate = agora
    if estado["estado"] != "continua":  # congela na hora em que o teste acabou
        ate = min(agora, pd.Timestamp(estado["quando"]) + HORA)
        horas = {p: h[h.index < ate] for p, h in horas.items()}
        res = {k: simular(horas, funding, reg, k, ate) for k in reg["trilhas"]}
    precos = {p: float(h["fechamento"].iloc[-1]) for p, h in horas.items()}
    diario = Diario(saida / "diario.db")
    novos = {k: diario.gravar(k, r, agora, precos) for k, r in res.items()}
    escrever(saida / "painel.html", reg, res, precos, estado, diario.divergencias(), agora)
    return {"agora": str(agora), "estado": estado["estado"], "novos": novos, "divergencias": diario.divergencias(), "precos": precos,
            "saldo": {k: round(float(r.saldo.iloc[-1]), 6) if len(r.saldo) else 0.0 for k, r in res.items()}}


def uma(registro: Path, saida: Path) -> dict:
    reg = json.loads(registro.read_text(encoding="utf-8"))
    agora = pd.Timestamp.now(tz="UTC").floor("s")
    horas, funding = baixar(reg["pares"], pd.Timestamp(reg["inicio"]) - AQUECIMENTO, agora)
    return rodada(horas, funding, reg, agora, saida)


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "uma":
        raise SystemExit(__doc__)
    print(json.dumps(uma(Path(sys.argv[2]), Path(sys.argv[3])), ensure_ascii=False))
