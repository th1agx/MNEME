"""Junta a leitura às cegas (leitura.json) com a chave e compara os modelos, pareados por caso.

Notas das contrárias: erro, força (só a força errada), discutível, certa (específica e correta), genérica (sem erro, sem razão específica).
Notas das teses: ok, erro, discutível. `motivo_falso`: motivo da espera que o dossiê ou a própria resposta contradiz.
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DADOS = AQUI.parents[2] / "dados" / "tese" / "comparacao_modelos"
ERRADAS = {"erro", "força", "discutível"}


def fracao(itens: list[dict], notas: set[str]) -> float:
    return sum(x["nota"] in notas for x in itens) / len(itens) if itens else float("nan")


def intervalo(itens: list[dict], a: str, b: str, notas: set[str], vezes: int = 10_000) -> tuple[float, float, float]:
    """Diferença a - b da fração, com 95% por reamostragem dos casos."""
    casos = sorted({x["caso"] for x in itens})
    por = {(m, c): [x for x in itens if x["modelo"] == m and x["caso"] == c] for m in (a, b) for c in casos}
    dif = lambda cs: fracao([x for c in cs for x in por[a, c]], notas) - fracao([x for c in cs for x in por[b, c]], notas)
    r = random.Random(0)
    v = sorted(dif([r.choice(casos) for _ in casos]) for _ in range(vezes))
    return dif(casos), v[int(0.025 * vezes)], v[int(0.975 * vezes) - 1]


def main() -> None:
    chave, leitura = json.loads((DADOS / "chave.json").read_text()), json.loads((AQUI / "leitura.json").read_text())
    if set(chave) != set(leitura["notas"]):
        sys.exit(f"Fichas sem nota ou a mais: {sorted(set(chave) ^ set(leitura['notas']))}")
    itens = [x | {"ficha": k, "nota": leitura["notas"][k]} for k, x in chave.items()]
    a, b = "gemini-helium", "qwen3-8b"
    for tipo in ("contrária", "tese"):
        for braco in ("debate", "unico", "todos"):
            for m in (b, a):
                g = [x for x in itens if x["tipo"] == tipo and x["modelo"] == m and braco in (x["braco"], "todos")]
                print(tipo, braco, m, len(g), {n: sum(x["nota"] == n for x in g) for n in sorted({x["nota"] for x in g})})
    c = [x for x in itens if x["tipo"] == "contrária"]
    for nome, notas in (("com fato errado", ERRADAS), ("sem contar discutíveis", {"erro", "força"}), ("específica e correta", {"certa"})):
        print(nome, "Gemini - Qwen: %+.2f [%+.2f, %+.2f]" % intervalo(c, a, b, notas))
    print("tese com erro Gemini - Qwen: %+.2f [%+.2f, %+.2f]" % intervalo([x for x in itens if x["tipo"] == "tese"], a, b, ERRADAS))
    for m in (b, a):
        print("motivo de espera falso", m, [f for f in leitura["motivo_falso"] if chave[f]["modelo"] == m], "de", sum(x["modelo"] == m and x["tipo"] == "tese" and x["decisao"] == "Aguardar" for x in itens))
        print("discutíveis/erros", m, [(x["ficha"], x["nota"]) for x in itens if x["modelo"] == m and x["nota"] in ERRADAS])


if __name__ == "__main__":
    main()
