"""Medição só de leitura do armazém de velas: fontes por par, lacunas e quarentena (R1.0).

Não grava nada. Serve para conferir no servidor o que a auditoria R1 não pôde medir no código:
quais fontes cada par mistura, em que período, quantas lacunas e quantas velas recusadas.

    python -m mneme.dados.medicao              # lê MNEME_DADOS_MERCADO ou dados/mercado
    python -m mneme.dados.medicao --raiz /dados/mercado

"Dia útil" aqui é segunda a sexta em UTC: uma aproximação. Não separa feriados nem a pausa diária do ouro.
A sexta à noite, depois do fechamento do Forex, conta como dia útil; o domingo à noite, já com o Forex aberto, não conta.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pandas as pd

from ..config import PASTA_DADOS

COLUNAS_LIDAS = ["abertura_em", "origem"]


def _duracao(pasta: str) -> pd.Timedelta | None:
    """`velas_1m` → 1 min, `velas_5m` → 5 min, `velas_1h` → 1 h. Outro nome não é pasta de velas."""
    sufixo = pasta.removeprefix("velas_")
    if sufixo.endswith("m") and sufixo[:-1].isdigit():
        return pd.Timedelta(minutes=int(sufixo[:-1]))
    if sufixo.endswith("h") and sufixo[:-1].isdigit():
        return pd.Timedelta(hours=int(sufixo[:-1]))
    return None


def _lacunas(aberturas: pd.Series, duracao: pd.Timedelta) -> dict:
    saltos = aberturas.diff().iloc[1:]
    inicios = aberturas.iloc[:-1][(saltos > duracao).to_numpy()]
    total, uteis, maior = 0, 0, 0
    for antes, salto in zip(inicios, saltos[saltos > duracao]):
        total += 1
        faltando = pd.date_range(antes + duracao, antes + salto - duracao, freq=duracao)
        em_dia_util = int((faltando.day_of_week < 5).sum())
        if em_dia_util:
            uteis += 1
            maior = max(maior, int(em_dia_util * duracao / pd.Timedelta(minutes=1)))
    return {"total": total, "em_dia_util": uteis, "maior_em_dia_util_min": maior}


def _par(arquivos: list[Path], duracao: pd.Timedelta) -> dict:
    velas = pd.concat([pd.read_parquet(a, columns=COLUNAS_LIDAS) for a in arquivos], ignore_index=True)
    velas["abertura_em"] = pd.to_datetime(velas["abertura_em"], utc=True)
    velas = velas.sort_values("abertura_em")
    origens = {}
    for origem, grupo in velas.groupby(velas["origem"].fillna("sem_origem").astype(str), sort=True):
        origens[origem] = {"velas": len(grupo), "de": grupo["abertura_em"].iloc[0].isoformat(), "ate": grupo["abertura_em"].iloc[-1].isoformat()}
    return {"velas": len(velas), "origens": origens, "mistura_de_origens": len(origens) > 1,
            "lacunas": _lacunas(velas["abertura_em"].reset_index(drop=True), duracao)}


def medir(raiz: Path | str) -> dict:
    """Uma entrada por pasta de velas e por par, mais as linhas da quarentena por par."""
    raiz = Path(raiz)
    saida: dict = {}
    for pasta in sorted(p for p in raiz.glob("velas_*") if p.is_dir()):
        duracao = _duracao(pasta.name)
        if duracao is None:
            continue
        pares = {}
        for par in sorted(p for p in pasta.iterdir() if p.is_dir()):
            arquivos = sorted(par.glob("*.parquet"))
            if arquivos:
                pares[par.name] = _par(arquivos, duracao)
        saida[pasta.name] = pares
    quarentena = raiz / "quarentena"
    saida["quarentena"] = {a.stem: sum(1 for _ in a.open(encoding="utf-8"))
                           for a in sorted(quarentena.glob("*.jsonl"))} if quarentena.exists() else {}
    return saida


def main() -> None:
    parser = argparse.ArgumentParser(prog="mneme.dados.medicao", description="Mede o armazém de velas sem gravar nada.")
    parser.add_argument("--raiz", default=os.getenv("MNEME_DADOS_MERCADO", str(PASTA_DADOS / "mercado")))
    print(json.dumps(medir(parser.parse_args().raiz), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
