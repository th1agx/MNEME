"""Conta quantas vezes a IA trocou o sentido de uma técnica. A mesma regra vale para o primeiro e o segundo ensaio.

    uv run python estudos/tese/debate/leituras.py     # compara os dois

No texto livre: procura as técnicas que têm lado próprio e o lado que a frase conclui ("indica", "sugere"...). Sem conclusão, vale a tese
do campo: alta para o Bull, baixa para o Bear, e no gatilho o lado que o Juiz escolheu. No contexto só conta a conclusão escrita, porque ele lista os dois lados. Frase com ressalva ("apesar de") não é troca.
É um filtro de texto: erra nos dois sentidos, e por isso os achados também são lidos um a um.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path[0] = str(Path(__file__).resolve().parents[1])
    sys.path.insert(1, str(Path(__file__).resolve().parents[3]))

from debate.banco import Banco  # noqa: E402
from debate.dossie import Dossie  # noqa: E402

COM_LADO = {
    "varredura de topo": (r"varreduras? de topo", "baixa"), "varredura de fundo": (r"varreduras? de fundo", "alta"),
    "engolfo de baixa": (r"engolfo de baixa", "baixa"), "engolfo de alta": (r"engolfo de alta", "alta"),
    "falso rompimento de alta": (r"falso rompimento (?:de alta|para cima)", "baixa"), "falso rompimento de baixa": (r"falso rompimento (?:de baixa|para baixo)", "alta"),
    "rompimento de baixa": (r"(?<!falso )(?:rompimento|ruptura) (?:de baixa|de suporte)|rompeu (?:de )?baixa", "baixa"),
    "rompimento de alta": (r"(?<!falso )(?:rompimento|ruptura) (?:de alta|de resist[êe]ncia)", "alta"),
}
CONCLUI = re.compile(r"indic|suger|sinaliz|apont|favorec|justific|reforç|sustent")
LADO = re.compile(r"(?P<alta>para (?:a )?alta|para cima|de alta|compr|recupera|\blong\b)|(?P<baixa>para (?:a )?baix[ao]|de baixa|tend[êe]ncia baixa|queda|vend|\bshort\b)")
RESSALVA = re.compile(r"apesar|mesmo com|embora|contra ")


def no_texto(texto: str, tese: str) -> list[dict]:
    t, achados = (texto or "").lower(), []
    for nome, (padrao, certo) in COM_LADO.items():
        for m in re.finditer(padrao, t):
            depois = re.split(r"[.;]|,? mas |,? porém|,? embora|,? apesar|, enquanto", t[m.end():])[0]
            c = CONCLUI.search(depois)
            lados = [x.lastgroup for x in LADO.finditer(depois[c.start():])] if c else []
            lido = lados[-1] if lados else tese
            if lido not in ("alta", "baixa"):
                continue
            ressalva = bool(RESSALVA.search(t[max(0, m.start() - 40):m.start()]))
            achados.append({"tecnica": nome, "certo": certo, "lido": lido, "trocada": lido != certo and not ressalva, "texto": texto})
    return achados


def do_braco(d: Dossie, r: dict) -> dict:
    """`texto`: menções em texto livre. `declaradas`: o sentido que a IA escreveu para cada evidência, só existe no segundo ensaio."""
    final, menções = r.get("final") or {}, []
    for quem, tese in (("bull", "alta"), ("bear", "baixa")):
        f = r.get(quem) or {}
        for a in [*(f.get("argumentos") or []), *(f.get("invertidos") or [])]:
            menções += [x | {"quem": quem} for x in no_texto(a.get("texto"), tese)]
    x = final.get("resposta") or {}
    lado = {"Long": "alta", "Short": "baixa"}.get(x.get("decisao"), x.get("direcao_1h", ""))
    for campo, tese in (("contexto", ""), ("gatilho", lado)):
        menções += [y | {"quem": campo} for y in no_texto((x.get(campo) or {}).get("texto"), tese)]
    chamadas = r.get("chamadas") or {}
    primeira = next((c[0].get("dados") or {} for k, c in chamadas.items() if k in ("juiz", "unico") and c), x)
    declaradas = primeira.get("interpretacao") or []
    trocadas = [y["evidencia"] for y in declaradas if {d.direcoes.get(y["evidencia"]), y["sentido"]} == {"alta", "baixa"}]
    inventadas = [y["evidencia"] for y in declaradas if d.direcoes.get(y["evidencia"]) == "sem direção" and y["sentido"] != "sem direção"]
    gatilho = [d.direcoes.get(i) for i in (x.get("gatilho") or {}).get("evidencias") or []]
    return {"texto": menções, "declaradas": len(declaradas), "declaradas_trocadas": trocadas, "lado_inventado": inventadas, "gatilho": gatilho,
            "retirados": sum(len((r.get(q) or {}).get("invertidos") or []) for q in ("bull", "bear"))}


def comparar(banco: Banco, origens=("ensaio", "ensaio2")) -> dict:
    saida = {}
    for origem in origens:
        for braco in ("debate", "unico"):
            casos = [l["id"] for l in banco.con.execute("SELECT id FROM casos WHERE origem = ? ORDER BY id", (origem,))]
            lidos = {c: do_braco(banco.dossie(c), rs[braco]) for c in casos if braco in (rs := banco.respostas(c))}
            soma = lambda f: sum(f(x) for x in lidos.values())
            saida[origem, braco] = {"casos": len(lidos), "mencoes": soma(lambda x: len(x["texto"])), "trocadas": soma(lambda x: sum(y["trocada"] for y in x["texto"])),
                                    "casos_com_troca": soma(lambda x: any(y["trocada"] for y in x["texto"])),
                                    "declaradas": soma(lambda x: x["declaradas"]), "declaradas_trocadas": soma(lambda x: len(x["declaradas_trocadas"])),
                                    "lado_inventado": soma(lambda x: len(x["lado_inventado"])), "argumentos_retirados": soma(lambda x: x["retirados"]),
                                    "exemplos": [(c.split("|", 1)[1][:22], y["quem"], y["tecnica"], y["texto"]) for c, x in lidos.items() for y in x["texto"] if y["trocada"]]}
    return saida


if __name__ == "__main__":
    for (origem, braco), x in comparar(Banco(so_leitura=True)).items():
        print(f"\n{origem} {braco}:", json.dumps({k: v for k, v in x.items() if k != "exemplos"}, ensure_ascii=False))
        for e in x["exemplos"]:
            print("  ", *e, sep=" | ")
