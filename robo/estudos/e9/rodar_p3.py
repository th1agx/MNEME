"""P3: carry de funding (spot comprado, perpétuo vendido), líquido de custos. Registro: estudos/e9/registro_p3_funding.json.

Só lê CSVs públicos; nenhuma ordem, nenhuma chave. Nada de 2026-02-01 em diante é aberto.

    python estudos/e9/rodar_p3.py dados/binance_vision/carry dados/e9/p3.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

FIM = pd.Timestamp("2026-02-01", tz="UTC")
PRINCIPAL = (pd.Timestamp("2024-12-01", tz="UTC"), FIM)
HISTORICO = {str(a): (pd.Timestamp(f"{a}-01-01", tz="UTC"), min(pd.Timestamp(f"{a + 1}-01-01", tz="UTC"), PRINCIPAL[0])) for a in (2021, 2022, 2023, 2024)}
ATIVOS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
SLIP = {"BTCUSDT": 1.0, "ETHUSDT": 1.0, "SOLUSDT": 2.0}
TAXAS = {"base": (10.0, 5.0, 1.0), "com_bnb": (7.5, 4.5, 1.0), "slippage_3x": (10.0, 5.0, 3.0)}  # spot, futuro (bps por lado), multiplicador do slippage
ALAVANCAGENS = (1, 2, 3)
MANUTENCAO = 0.01
REFERENCIA_AA = 0.04
MEDIA_V2 = 21


def custos(ativo: str, cenario: str) -> tuple[float, float, float]:
    """(taxa spot, taxa futuro, slippage por perna e lado), em fração."""
    spot, fut, mult = TAXAS[cenario]
    return spot / 1e4, fut / 1e4, SLIP[ativo] * mult / 1e4


# --- leitura -----------------------------------------------------------------------------------------------------------------

def _csvs(pasta: Path) -> list[Path]:
    """Só arquivos com mês no nome anterior a FIM. Sem data no nome, ou de FIM em diante, nunca é aberto."""
    fora = []
    for a in sorted(pasta.glob("*.csv")):
        m = re.search(r"(\d{4}-\d{2})\.csv$", a.name)
        if m and pd.Timestamp(m.group(1), tz="UTC") < FIM:
            fora.append(a)
    return fora


def _tempo(t: pd.Series) -> pd.DatetimeIndex:
    """Milissegundos ou microssegundos (o spot mudou em 2025): decidido linha a linha."""
    t = t.astype("int64")
    ms = np.where(t > 10**14, t // 1000, t)
    return pd.DatetimeIndex(pd.to_datetime(ms, unit="ms", utc=True))


def ler_klines(pasta: Path) -> pd.DataFrame:
    partes = []
    for arq in _csvs(pasta):
        d = pd.read_csv(arq, header=None, usecols=[0, 1, 2, 4], names=["t", "abertura", "maxima", "fechamento"], dtype=str)
        partes.append(d[d["t"].str.isdigit()])
    d = pd.concat(partes)
    d.index = _tempo(d["t"])
    d = d.drop(columns="t").astype(float)
    d = d[~d.index.duplicated()].sort_index()
    return d[d.index < FIM]


def ler_funding(pasta: Path) -> pd.Series:
    f = pd.concat([pd.read_csv(a) for a in _csvs(pasta)])
    idx = _tempo(f["calc_time"]).floor("h")  # a marca vem com alguns ms de atraso
    s = pd.Series(f["last_funding_rate"].astype(float).to_numpy(), index=idx)
    s = s[~s.index.duplicated()].sort_index()
    return s[s.index < FIM]


def montar(raiz: Path, ativo: str) -> tuple[pd.DataFrame, pd.Series]:
    """Uma linha por hora em que as três séries de preço existem."""
    partes = {n: ler_klines(raiz / n / ativo) for n in ("spot", "perp", "marca")}
    d = pd.DataFrame({"s_ab": partes["spot"]["abertura"], "s_fe": partes["spot"]["fechamento"], "f_ab": partes["perp"]["abertura"],
                      "f_fe": partes["perp"]["fechamento"], "m_ab": partes["marca"]["abertura"], "m_max": partes["marca"]["maxima"]}).dropna()
    return d, ler_funding(raiz / "funding" / ativo)


# --- simulação ---------------------------------------------------------------------------------------------------------------

def sinal_v2(funding: pd.Series) -> pd.Series:
    """True = posicionado. Decidido com as liquidações até a hora t (inclusive); quem usa aplica a partir da hora seguinte."""
    return funding.rolling(MEDIA_V2, min_periods=MEDIA_V2).mean() > 0


def simular(d: pd.DataFrame, funding: pd.Series, alav: int, taxa_spot: float, taxa_fut: float, slip: float, alvo: pd.Series | None = None) -> dict:
    """Capital inicial 1. `alvo` (V2) diz, por hora de funding, se deve estar posicionado; sem ele, posicionado do início ao fim (V1).

    Contas: `caixa` fora de posição; em posição, `q` comprado no spot e vendido no perpétuo, `margem` no futuro (já com o
    realizado e o funding) e `f_ent`, o preço médio da venda. Capital = q*spot + margem + q*(f_ent - futuro).
    O custo (taxas e slippage) é somado à parte: capital final - 1 = funding + base - custos.
    """
    horas = d.index
    s_ab, s_fe, f_ab, f_fe, m_ab, m_max = (d[c].to_numpy(float) for c in ("s_ab", "s_fe", "f_ab", "f_fe", "m_ab", "m_max"))
    fr = funding.reindex(horas).to_numpy(float)
    if alvo is None:
        quer = np.ones(len(d), bool)
    else:
        # a decisão tomada na hora t só vale a partir da abertura da hora seguinte
        quer = alvo.reindex(horas, method="ffill").shift(1, fill_value=False).to_numpy(bool)
    caixa, q, margem, f_ent = 1.0, 0.0, 0.0, 0.0
    custo = renda_funding = 0.0
    aberturas = rebalanceamentos = liquidacoes_funding = negativas = 0
    menor_margem = np.inf
    maior_alta = 0.0
    s_entrada = None
    reduzir = False
    capital = np.empty(len(d))
    custo_ac = np.empty(len(d))

    def fechar(i: int, fracao: float) -> None:
        """Fecha `fracao` das duas pernas na abertura da hora i; o dinheiro do spot vai para a margem."""
        nonlocal q, margem, custo
        dq = q * fracao
        preco_spot, preco_fut = s_ab[i] * (1 - slip), f_ab[i] * (1 + slip)
        margem += dq * preco_spot * (1 - taxa_spot) + dq * (f_ent - preco_fut) - dq * preco_fut * taxa_fut
        custo += dq * (s_ab[i] * slip + preco_spot * taxa_spot + f_ab[i] * slip + preco_fut * taxa_fut)
        q -= dq

    for i in range(len(d)):
        # 1) funding da posição que veio de antes desta hora
        if q > 0 and np.isfinite(fr[i]):
            pago = fr[i] * q * m_ab[i]
            margem += pago
            renda_funding += pago
            liquidacoes_funding += 1
            negativas += fr[i] < 0
        # 2) ordens na abertura
        ultima = i == len(d) - 1
        if q > 0 and (ultima or not quer[i]):
            fechar(i, 1.0)
            caixa, margem, reduzir = margem, 0.0, False
        elif q > 0 and reduzir:
            valor = q * s_ab[i] + margem + q * (f_ent - f_ab[i])
            novo_q = valor * alav / ((alav + 1) * s_ab[i])
            if 0 < novo_q < q:
                fechar(i, 1 - novo_q / q)
                rebalanceamentos += 1
            reduzir = False
        elif q == 0 and quer[i] and not ultima:
            preco_spot, preco_fut = s_ab[i] * (1 + slip), f_ab[i] * (1 - slip)
            nocional = caixa * alav / (alav + 1)
            q = nocional / (preco_spot * (1 + taxa_spot))
            margem = caixa - q * preco_spot * (1 + taxa_spot) - q * preco_fut * taxa_fut
            custo += q * (s_ab[i] * slip + preco_spot * taxa_spot + f_ab[i] * slip + preco_fut * taxa_fut)
            f_ent, caixa, s_entrada = preco_fut, 0.0, s_ab[i]
            aberturas += 1
        # 3) risco dentro da hora e marcação no fechamento
        if q > 0:
            if margem + q * (f_ent - m_max[i]) <= MANUTENCAO * q * m_max[i]:
                return {"liquidado": True, "quando": str(horas[i]), "alta_desde_a_entrada": float(m_max[i] / s_entrada - 1)}
            razao = (margem + q * (f_ent - f_fe[i])) / (q * f_fe[i])
            menor_margem = min(menor_margem, razao)
            maior_alta = max(maior_alta, m_max[i] / s_entrada - 1)
            if razao < 0.5 / alav:
                reduzir = True
            capital[i] = q * s_fe[i] + margem + q * (f_ent - f_fe[i])
        else:
            capital[i] = caixa
        custo_ac[i] = custo

    final = float(capital[-1])
    anos = (horas[-1] - horas[0]).total_seconds() / (365 * 86400)
    cap = pd.Series(capital, index=horas)
    bruto = cap + pd.Series(custo_ac, index=horas)  # capital sem os custos
    mensal = pd.Series(np.diff(np.concatenate([[1.0], cap.resample("MS").last().dropna().to_numpy()])), index=cap.resample("MS").last().dropna().index)
    janela30 = cap.resample("D").last().dropna().diff(30)
    return {"liquidado": False, "final": final, "total": final - 1, "anualizado": (final - 1) / anos, "anos": anos,
            "funding": renda_funding, "custos": custo, "base": final - 1 - renda_funding + custo,
            "aberturas": aberturas, "rebalanceamentos": rebalanceamentos, "funding_liquidacoes": liquidacoes_funding,
            "fracao_funding_negativo": negativas / liquidacoes_funding if liquidacoes_funding else None,
            "maior_queda": float((cap.cummax() - cap).max()), "menor_margem_sobre_futuro": float(menor_margem), "maior_alta_desde_a_entrada": float(maior_alta),
            "pior_30_dias": float(janela30.min()) if janela30.notna().any() else None,
            "mensal": {str(k.date())[:7]: float(v) for k, v in mensal.items()},
            "_bruto_diario": np.diff(np.concatenate([[1.0], bruto.resample("D").last().dropna().to_numpy()])),
            "_capital": cap}


def intervalo_anualizado(bruto_diario: np.ndarray, custo_total: float, anos: float, rng: np.random.Generator, bloco: int = 7, sorteios: int = 20_000,
                         alfa: float = 0.05 / 3) -> list[float]:
    """Bootstrap circular em blocos de dias do resultado sem custos; o custo entra inteiro, anualizado."""
    n = len(bruto_diario)
    ini = rng.integers(0, n, size=(sorteios, int(np.ceil(n / bloco))))
    idx = ((ini[:, :, None] + np.arange(bloco)) % n).reshape(sorteios, -1)[:, :n]
    anual = bruto_diario[idx].mean(1) * 365 - custo_total / anos
    return [float(np.quantile(anual, alfa / 2)), float(np.quantile(anual, 1 - alfa / 2))]


def blocos(cap: pd.Series, n: int = 4) -> list[float]:
    cortes = np.linspace(0, len(cap) - 1, n + 1).astype(int)
    v = np.concatenate([[1.0], cap.to_numpy()[cortes[1:]]])
    return [float(x) for x in np.diff(v)]


def passa(anualizado: float, inferior: float, blocos_: list[float]) -> bool:
    return bool(anualizado > REFERENCIA_AA and inferior > REFERENCIA_AA and sum(b > 0 for b in blocos_) >= 3)


def _limpar(r: dict) -> dict:
    return {k: v for k, v in r.items() if not k.startswith("_")}


def processar(raiz: Path, ativo: str, rng: np.random.Generator) -> dict:
    d, funding = montar(raiz, ativo)
    alvo = sinal_v2(funding)
    jan = d[(d.index >= PRINCIPAL[0]) & (d.index < PRINCIPAL[1])]
    f_jan = funding.reindex(jan.index).dropna()
    saida = {"horas": len(jan), "de": str(jan.index[0]), "ate": str(jan.index[-1]), "liquidacoes_de_funding": len(f_jan),
             "funding_medio_aa": float(f_jan.mean() * 3 * 365), "fracao_funding_negativo_no_periodo": float((f_jan < 0).mean()),
             "base_media_bps": float((jan["f_fe"] / jan["s_fe"] - 1).mean() * 1e4), "base_min_bps": float((jan["f_fe"] / jan["s_fe"] - 1).min() * 1e4),
             "base_max_bps": float((jan["f_fe"] / jan["s_fe"] - 1).max() * 1e4), "principal": {}, "historico": {}}
    for nome, sinal in (("V1", None), ("V2", alvo)):
        for alav in ALAVANCAGENS:
            for cen in TAXAS:
                ts, tf, sl = custos(ativo, cen)
                r = simular(jan, funding, alav, ts, tf, sl, sinal)
                if not r["liquidado"]:
                    r["blocos"] = blocos(r["_capital"])
                    r["intervalo_aa"] = intervalo_anualizado(r["_bruto_diario"], r["custos"], r["anos"], rng)
                    if nome == "V1" and alav == 1 and cen == "base":
                        saida["passa"] = passa(r["anualizado"], r["intervalo_aa"][0], r["blocos"])
                saida["principal"][f"{nome}_{alav}x_{cen}"] = _limpar(r)
    for ano, (a, b) in HISTORICO.items():
        pedaco = d[(d.index >= a) & (d.index < b)]
        if len(pedaco) < 24 * 60:
            continue
        ts, tf, sl = custos(ativo, "base")
        saida["historico"][ano] = {f"{n}_{alav}x": _limpar(simular(pedaco, funding, alav, ts, tf, sl, s)) for n, s in (("V1", None), ("V2", alvo)) for alav in (1, 2)}
        for r in saida["historico"][ano].values():
            r.pop("mensal", None)
    ts, tf, sl = custos(ativo, "base")
    ida_volta = 2 * (ts + tf + 2 * sl)
    medio_dia = f_jan.mean() * 3
    saida["ida_e_volta_bps"] = ida_volta * 1e4
    saida["dias_para_pagar_o_custo"] = float(ida_volta / medio_dia) if medio_dia > 0 else None
    return saida


def main(raiz: Path, destino: Path) -> None:
    rng = np.random.default_rng(20261214)
    resultado = {"registro": "estudos/e9/registro_p3_funding.json", "referencia_aa": REFERENCIA_AA, "ativos": {a: processar(raiz, a, rng) for a in ATIVOS}}
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
