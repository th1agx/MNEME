"""Medidas do terceiro ensaio: antes da correção e no fim. Não lê preço posterior ao instante.

    uv run python estudos/tese/debate_v3/medir.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path[0] = str(Path(__file__).resolve().parents[1])
    sys.path.insert(1, str(Path(__file__).resolve().parents[3]))

from debate.debate import oposta  # noqa: E402
from debate.leituras import no_texto  # noqa: E402
from debate_v3.banco import Banco  # noqa: E402
from debate_v3.juizo import TEMPO, conferir  # noqa: E402
from debate_v3.sinais import Dossie3, aconteceu  # noqa: E402


def _uma(d: Dossie3, dados: dict | None, planos: list[str]) -> dict:
    c = conferir(dados, d, planos)
    r = dados or {}
    quer = str(r.get("decisao", "Aguardar")).split()[0]
    lado = {"Long": "alta", "Short": "baixa"}.get(quer, r.get("direcao_1h", ""))
    livres = [(x["leitura"], x["certo"]) for x in c["leituras"]] + [((r.get("gatilho") or {}).get("texto"), lado)]
    mencoes = [y for t, tese in livres for y in no_texto(t, tese)]
    return {"quer_entrar": quer != "Aguardar", "decisao": c["decisao"], "direcao": c["direcao_1h"], "leituras": len(c["leituras"]),
            "com_tempo": sum(bool(x["tempo"] and TEMPO.search(x["leitura"])) for x in c["leituras"]), "tempos_trocados": c["tempos_trocados"],
            "sentidos_trocados": [x["evidencia"] for x in c["leituras"] if oposta(x["certo"], x["sentido"])], "omitidas": c["omitidas"], "respostas_fracas": c["respostas_fracas"],
            "confianca": c["confianca_declarada"], "confianca_maxima": c["confianca_maxima"], "qualidade": c["qualidade"], "confianca_excede": (c["confianca_declarada"] or 50) > c["confianca_maxima"],
            "invalidacao_acontecida": [x["id"] for x in c["invalidacao"] if aconteceu(x)], "erro": c["erro_leitura"] or c["erro_operacao"],
            "mencoes": len(mencoes), "mencoes_trocadas": [y["texto"] for y in mencoes if y["trocada"]]}


def do_caso(d: Dossie3, r: dict, planos: list[str] | None = None) -> dict:
    planos = r.get("planos", planos) or []
    final = r["final"]
    antes = next(c for k, c in r["chamadas"].items() if k in ("juiz", "unico"))[0]["dados"]
    fim = _uma(d, final.get("resposta"), planos)
    fim |= {"confianca": final["confianca"], "confianca_excede": final["confianca"] > fim["confianca_maxima"], "entrou": final["decisao"] != "Aguardar", "recusada": bool(fim["quer_entrar"] and final["decisao"] == "Aguardar")}
    return {"antes": _uma(d, antes, planos), "final": fim, "correcoes": r.get("correcoes", 0)}


def resumo(banco: Banco) -> dict:
    saida = {}
    for braco in ("debate", "unico"):
        ms = [do_caso(banco.dossie(l["id"]), rs[braco]) for l in banco.con.execute("SELECT id FROM casos ORDER BY momento, ativo").fetchall() if braco in (rs := banco.respostas(l["id"]))]
        saida[braco] = {"casos": len(ms), "correcoes": sum(m["correcoes"] for m in ms), "recusadas_no_fim": sum(m["final"]["recusada"] for m in ms)}
        for fase in ("antes", "final"):
            x = [m[fase] for m in ms]
            entradas = [y for y in x if (y["quer_entrar"] if fase == "antes" else y["entrou"])]
            soma = lambda campo, de=x: sum(len(y[campo]) for y in de)
            saida[braco][fase] = {"entradas": len(entradas), "entradas_com_omissao": sum(bool(y["omitidas"]) for y in entradas), "casos_com_omissao": sum(bool(y["omitidas"]) for y in x), "omitidas": soma("omitidas"),
                                  "leituras": sum(y["leituras"] for y in x), "sentidos_trocados": soma("sentidos_trocados"), "tempos_trocados": soma("tempos_trocados"), "mencoes": sum(y["mencoes"] for y in x),
                                  "mencoes_trocadas": soma("mencoes_trocadas"), "confianca_excede": sum(y["confianca_excede"] for y in x), "invalidacao_acontecida": soma("invalidacao_acontecida"),
                                  "respostas_fracas": soma("respostas_fracas", entradas), "com_erro": sum(bool(y["erro"]) for y in x)}
    return saida


if __name__ == "__main__":
    print(json.dumps(resumo(Banco(so_leitura=True)), ensure_ascii=False, indent=1))
