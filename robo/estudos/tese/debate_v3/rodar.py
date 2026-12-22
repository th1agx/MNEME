"""Terceiro ensaio do D1: 12 casos inéditos. Uso, na pasta robo/:

    caffeinate -i uv run python estudos/tese/debate_v3/rodar.py ensaio3
    uv run python estudos/tese/debate_v3/rodar.py provar      # funcionamento em instantes já queimados, sem gravar

Não envia ordem, não calcula resultado e não tem comando para a rodada completa. Pausa no horário do gravador oficial.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path[0] = str(Path(__file__).resolve().parents[1])
    sys.path.insert(1, str(Path(__file__).resolve().parents[3]))

import pandas as pd  # noqa: E402

from debate.banco import agora  # noqa: E402
from debate.dados import ATIVOS, Historico  # noqa: E402
from debate.debate import braco_regra  # noqa: E402
from debate.llm import Cliente  # noqa: E402
from debate.rodar import ClienteQueEspera  # noqa: E402
from debate_v3 import juizo, sinais  # noqa: E402
from debate_v3.banco import PASTA, Banco  # noqa: E402

BRACOS = {"debate": juizo.braco_debate, "unico": juizo.braco_unico}


def casos() -> list[tuple[str, pd.Timestamp]]:
    return [(a, m) for m in pd.date_range("2025-01-20 06:45", periods=4, freq="17D5h30min", tz="UTC") for a in ATIVOS]


def impressao() -> dict[str, str]:
    pasta = Path(__file__).parent
    arquivos = [*sorted(pasta.glob("*.py")), *(pasta.parent / "debate" / n for n in ("dados.py", "semantica.py", "dossie.py", "debate.py", "llm.py", "rodar.py", "banco.py"))]
    return {f"{a.parent.name}/{a.name}": hashlib.sha256(a.read_bytes()).hexdigest() for a in arquivos}


def ensaio(banco: Banco) -> None:
    marca = PASTA / "impressao.json"
    if not marca.exists():
        marca.write_text(json.dumps(impressao(), indent=1))
    elif json.loads(marca.read_text()) != impressao():
        raise SystemExit("O código mudou depois do começo do ensaio.")
    fonte, lista = Historico(), casos()
    for i, (ativo, momento) in enumerate(lista):
        chave = f"ensaio3|{ativo}|{momento.isoformat()}"
        d = banco.dossie(chave)
        if d is None:
            d = sinais.montar(ativo, momento, fonte.janela(ativo, momento))
            banco.caso(chave, "ensaio3", d)
        feitos = banco.respostas(chave)
        cliente = ClienteQueEspera(Cliente(), lambda: banco.etapa(chave, "pausa", "espera o horário do gravador oficial"))
        for braco in ("debate", "unico") if i % 2 == 0 else ("unico", "debate"):
            if braco not in feitos:
                banco.resposta(chave, braco, BRACOS[braco](d, cliente, lambda etapa, texto="": banco.etapa(chave, etapa, texto)), agora())
        if "regra" not in feitos:
            banco.resposta(chave, "regra", {"final": braco_regra(d)}, agora())
        banco.etapa(chave, "pronto")
        print(f"{agora():%H:%M:%S} {i + 1}/{len(lista)} {ativo} {momento:%Y-%m-%d %H:%M}", flush=True)


def provar(ativo: str, momento: str, braco: str) -> None:
    m = pd.Timestamp(momento, tz="UTC")
    if f"{m:%Y-%m}" != "2025-04":
        raise SystemExit("A prova de funcionamento só usa instantes de abril de 2025, já queimados.")
    d = sinais.montar(ativo, m, Historico().janela(ativo, m))
    print(d.texto, "\n")
    r = BRACOS[braco](d, ClienteQueEspera(Cliente()), lambda e, t="": print("...", e, t, flush=True))
    for nome, lista in r["chamadas"].items():
        for c in lista:
            print(nome, c["tokens_lidos"], c["tokens"], c["segundos"], "CORTADA" if c["cortada"] else "", json.dumps(c["dados"], ensure_ascii=False))
    print(json.dumps({k: v for k, v in r["final"].items() if k not in ("resposta", "leituras")}, ensure_ascii=False))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("comando", choices=["ensaio3", "provar"])
    p.add_argument("--ativo", default="SOLUSDT", choices=ATIVOS)
    p.add_argument("--momento", default="2025-04-25 03:00")
    p.add_argument("--braco", default="unico", choices=list(BRACOS))
    a = p.parse_args()
    if a.comando == "provar":
        return provar(a.ativo, a.momento, a.braco)
    PASTA.mkdir(parents=True, exist_ok=True)
    ensaio(Banco())


if __name__ == "__main__":
    main()
