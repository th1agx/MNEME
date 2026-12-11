"""Relatório diário de qualidade das velas de 1 minuto, por instrumento (R1.3).

Só registra. Nenhuma vela é recusada, corrigida ou apagada por ele, e nenhum consumidor o lê ainda: os limiares
abaixo são um ponto de partida, a calibrar com 30 dias de relatório antes de qualquer uso no risco (decisão D5).

- esperadas: minutos do dia (UTC) com o mercado aberto, pela sessão do catálogo. Feriados não são descontados.
- faltando_em_sessao, lacunas_em_sessao, maior_lacuna_min: o que não chegou com o mercado aberto.
- fora_de_sessao: velas gravadas com o mercado fechado (fonte suspeita ou sessão errada).
- recusadas: linhas da quarentena com abertura nesse dia.
- atraso_s: da hora em que a vela fechou até a hora em que chegou; vazio para histórico importado.
- saltos: retornos de um minuto maiores que `SALTO_X_MEDIANA` vezes a mediana dos retornos não nulos do dia.
- parado_max_min: maior sequência de velas sem nenhum movimento e iguais ao fechamento anterior (fonte congelada).

    python -m mneme.dados.qualidade                    # ontem, em UTC; grava em <raiz>/qualidade/<dia>.json
    python -m mneme.dados.qualidade --dia 2026-12-08
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import PASTA_DADOS
from ..instrumentos import catalogo, sessao_aberta
from .armazem import ArmazemVelas, agora_utc

SALTO_X_MEDIANA = 10
UM_MINUTO = pd.Timedelta(minutes=1)


def _maior_sequencia(marcas: np.ndarray) -> tuple[int, int]:
    """Quantas sequências de True e o tamanho da maior."""
    sequencias, atual, maior = 0, 0, 0
    for m in marcas:
        if m:
            atual += 1
            if atual == 1:
                sequencias += 1
            maior = max(maior, atual)
        else:
            atual = 0
    return sequencias, maior


def _recusadas(raiz: Path, par: str, dia: date) -> int:
    arquivo = raiz / "quarentena" / f"{par}.jsonl"
    if not arquivo.exists():
        return 0
    total = 0
    for texto in arquivo.read_text(encoding="utf-8").splitlines():
        try:
            abertura = pd.Timestamp(json.loads(texto)["abertura_em"])
        except (ValueError, KeyError, TypeError):
            continue
        total += abertura.tz_convert("UTC").date() == dia if abertura.tzinfo else abertura.date() == dia
    return int(total)


def _par(raiz: Path, armazem: ArmazemVelas, par: str, dia: date) -> dict:
    instrumento = catalogo().get(par)
    inicio = pd.Timestamp(dia, tz="UTC")
    velas = armazem.ler(par, inicio=inicio.to_pydatetime(), fim=(inicio + pd.Timedelta(days=1)).to_pydatetime())
    minutos = pd.date_range(inicio, periods=1440, freq="min")
    presentes = minutos.isin(velas.index)
    r: dict = {"fora_do_catalogo": instrumento is None, "sessao": instrumento.sessao if instrumento else None, "recebidas": len(velas)}

    if instrumento:
        aberto = np.array([sessao_aberta(instrumento.sessao, m.to_pydatetime()) for m in minutos])
        lacunas, maior = _maior_sequencia(aberto & ~presentes)
        fora = int((~aberto & presentes).sum())
        r.update(esperadas=int(aberto.sum()), faltando_em_sessao=int((aberto & ~presentes).sum()), lacunas_em_sessao=lacunas,
                 maior_lacuna_min=maior, fora_de_sessao=fora)
    else:
        r.update(esperadas=None, faltando_em_sessao=None, lacunas_em_sessao=None, maior_lacuna_min=None, fora_de_sessao=None)

    r["origens"] = {str(k): int(v) for k, v in velas["origem"].fillna("sem_origem").value_counts().sort_index().items()}
    r["lados"] = {str(k): int(v) for k, v in velas["lado"].value_counts().sort_index().items()}
    r["recusadas"] = _recusadas(raiz, par, dia)

    recebido = pd.to_datetime(velas["recebido_em"], utc=True)
    atraso = ((recebido - (velas.index + UM_MINUTO)).dt.total_seconds()).dropna()
    r["atraso_s"] = {"mediana": float(atraso.median()), "maximo": float(atraso.max())} if len(atraso) else None

    retorno = np.log(velas["fechamento"]).diff().abs().iloc[1:]
    base = retorno[retorno > 0].median() if (retorno > 0).any() else np.nan
    saltos = retorno[retorno > SALTO_X_MEDIANA * base] if np.isfinite(base) else retorno.iloc[:0]
    r["saltos"] = len(saltos)
    r["saltos_em"] = [t.isoformat() for t in saltos.index[:10]]

    anterior = velas["fechamento"].shift()
    parada = ((velas["abertura"] == velas["maxima"]) & (velas["maxima"] == velas["minima"]) & (velas["minima"] == velas["fechamento"])
              & (velas["fechamento"] == anterior)).to_numpy()
    r["parado_max_min"] = _maior_sequencia(parada)[1]
    return r


def relatorio_dia(raiz: Path | str, dia: date, gravar: bool = False) -> dict:
    """Uma entrada por par com pasta em `velas_1m`. Instrumento do catálogo sem pasta (nunca coletado) não entra."""
    raiz = Path(raiz)
    armazem = ArmazemVelas(raiz)
    pasta = raiz / armazem.diretorio
    pares = sorted(p.name for p in pasta.iterdir() if p.is_dir()) if pasta.exists() else []
    relatorio = {par: _par(raiz, armazem, par, dia) for par in pares}
    if gravar:
        destino = raiz / "qualidade" / f"{dia.isoformat()}.json"
        destino.parent.mkdir(parents=True, exist_ok=True)
        temporario = destino.with_suffix(".tmp")
        temporario.write_text(json.dumps(relatorio, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(temporario, destino)
    return relatorio


def main() -> None:
    parser = argparse.ArgumentParser(prog="mneme.dados.qualidade", description="Relatório diário de qualidade das velas.")
    parser.add_argument("--raiz", default=os.getenv("MNEME_DADOS_MERCADO", str(PASTA_DADOS / "mercado")))
    parser.add_argument("--dia", type=date.fromisoformat, default=agora_utc().date() - timedelta(days=1))
    args = parser.parse_args()
    print(json.dumps(relatorio_dia(args.raiz, args.dia, gravar=True), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
