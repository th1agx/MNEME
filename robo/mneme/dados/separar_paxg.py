"""Separa o PAXG que foi gravado como XAUUSD até 11/12/2026 (R1.2). Sem `--aplicar`, só conta.

O token vai para `PAXGUSDT`, com a hora de chegada original e `lado = ultimo`. Antes de mexer, cada arquivo de XAUUSD
alterado é copiado para `backup/r12_paxg/<instante>/`. `--restaurar <pasta>` devolve esses arquivos.

    python -m mneme.dados.separar_paxg                       # conta o que seria movido
    python -m mneme.dados.separar_paxg --aplicar              # move, com cópia de segurança
    python -m mneme.dados.separar_paxg --restaurar /dados/mercado/backup/r12_paxg/20261211T120000
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
from datetime import datetime
from pathlib import Path

import pandas as pd

from ..config import PASTA_DADOS
from .armazem import ArmazemVelas, agora_utc
from .velas import COLUNAS, com_lado

OURO, PAXG = "XAUUSD", "PAXGUSDT"
ORIGEM_PAXG = f"binance:{PAXG}"


def separar(raiz: Path | str, aplicar: bool = False, agora: datetime | None = None) -> dict:
    raiz, agora = Path(raiz), agora or agora_utc()
    armazem = ArmazemVelas(raiz)
    pasta_ouro = raiz / armazem.diretorio / OURO
    com_paxg = []
    for arquivo in sorted(pasta_ouro.glob("*.parquet")):
        velas = com_lado(pd.read_parquet(arquivo))
        e_paxg = velas["origem"] == ORIGEM_PAXG
        if e_paxg.any():
            com_paxg.append((arquivo, velas, e_paxg))
    resumo = {"aplicado": aplicar, "dias": len(com_paxg), "velas_paxg": int(sum(m.sum() for _, _, m in com_paxg)), "movidas": 0, "copia": None}
    if not aplicar or not com_paxg:
        return resumo

    copia = raiz / "backup" / "r12_paxg" / agora.strftime("%Y%m%dT%H%M%S") / armazem.diretorio / OURO
    copia.mkdir(parents=True, exist_ok=False)
    for arquivo, _, _ in com_paxg:
        shutil.copy2(arquivo, copia / arquivo.name)

    for arquivo, velas, e_paxg in com_paxg:
        token = velas[e_paxg].assign(lado="ultimo")
        gravadas = armazem.gravar(PAXG, token[COLUNAS], agora)
        ja_existiam = len(token) - gravadas
        resumo["movidas"] += len(token)
        if ja_existiam:
            resumo.setdefault("ja_em_paxgusdt", 0)
            resumo["ja_em_paxgusdt"] += ja_existiam  # o coletor novo já tinha gravado esse minuto; fica a primeira versão
        resto = velas[~e_paxg]
        if resto.empty:
            arquivo.unlink()
        else:
            temporario = arquivo.with_suffix(".tmp")
            resto[COLUNAS].to_parquet(temporario, index=False, compression="zstd")
            os.replace(temporario, arquivo)
    resumo["copia"] = str(copia.parents[1])
    return resumo


def restaurar(raiz: Path | str, copia: Path | str) -> int:
    """Devolve os arquivos de XAUUSD da cópia. As velas já gravadas em PAXGUSDT ficam (são do token e não atrapalham)."""
    raiz, copia = Path(raiz), Path(copia)
    devolvidos = 0
    for arquivo in sorted(copia.rglob("*.parquet")):
        destino = raiz / arquivo.relative_to(copia)
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(arquivo, destino)
        devolvidos += 1
    return devolvidos


def main() -> None:
    parser = argparse.ArgumentParser(prog="mneme.dados.separar_paxg", description=__doc__.splitlines()[0])
    parser.add_argument("--raiz", default=os.getenv("MNEME_DADOS_MERCADO", str(PASTA_DADOS / "mercado")))
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--aplicar", action="store_true")
    grupo.add_argument("--restaurar", metavar="PASTA")
    args = parser.parse_args()
    if args.restaurar:
        print(json.dumps({"restaurados": restaurar(args.raiz, args.restaurar)}))
    else:
        print(json.dumps(separar(args.raiz, aplicar=args.aplicar), ensure_ascii=False))


if __name__ == "__main__":
    main()
