"""Mede cada modelo com a régua do ensaio 3 e gera as fichas às cegas.

    uv run python estudos/tese/comparacao_modelos/medir.py            # medidas automáticas
    uv run python estudos/tese/comparacao_modelos/medir.py fichas     # fichas.json (sem modelo) e chave.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path[0] = str(Path(__file__).resolve().parents[1])
    sys.path.insert(1, str(Path(__file__).resolve().parents[3]))

from comparacao_modelos.fichas import embaralhar, inventados  # noqa: E402
from comparacao_modelos.rodar import PASTA  # noqa: E402
from debate_v3 import juizo  # noqa: E402
from debate_v3.banco import PASTA as PASTA_V3  # noqa: E402
from debate_v3.banco import Banco  # noqa: E402
from debate_v3.medir import resumo  # noqa: E402

TETOS = {"bull": juizo.TETO_DEFENSOR, "bear": juizo.TETO_DEFENSOR, "juiz": juizo.TETO_JUIZ, "unico": juizo.TETO_UNICO}
SEMENTE = 20261219


def bancos() -> dict[str, Path]:
    return {"ensaio3-original": PASTA_V3 / "debate_v3.db"} | {p.stem: p for p in sorted(PASTA.glob("*.db"))}


def respostas(banco: Banco):
    for l in banco.con.execute("SELECT id FROM casos ORDER BY momento, ativo").fetchall():
        for braco, r in banco.respostas(l["id"]).items():
            if braco in ("debate", "unico"):
                yield l["id"], banco.dossie(l["id"]), braco, r


def textos(r: dict) -> list[str]:
    q = r["final"].get("resposta") or {}
    return [x.get(c, "") for lista, c in (("favoraveis", "leitura"), ("contrarias", "porque")) for x in q.get(lista) or []] + [q.get("tese", ""), (q.get("gatilho") or {}).get("texto", ""), (q.get("contexto") or {}).get("texto", "")]


def operacao(banco: Banco) -> dict:
    s = {"casos": 0, "chamadas": 0, "segundos": 0.0, "tokens_lidos": 0, "tokens": 0, "cortadas": 0, "acima_do_teto_do_qwen": 0, "sem_json": 0, "falhas": 0, "numeros_inventados": 0, "versoes": set(), "decisoes": {}}
    for _, d, braco, r in respostas(banco):
        s["casos"] += 1
        s["numeros_inventados"] += sum(len(inventados(t, d.texto)) for t in textos(r))
        s["decisoes"].setdefault(braco, []).append(r["final"]["decisao"])
        for nome, lista in r["chamadas"].items():
            for i, c in enumerate(lista):
                s["chamadas"] += 1
                s["cortadas"] += c["cortada"]
                s["sem_json"] += c["dados"] is None
                s["falhas"] += len(c.get("falhas", []))
                s["acima_do_teto_do_qwen"] += c["tokens"] > (TETOS[nome] if i == 0 else juizo.TETO_CORRECAO)
                s["versoes"].add(c.get("versao") or "-")
                for campo in ("segundos", "tokens_lidos", "tokens"):
                    s[campo] += c[campo]
    return s | {"versoes": sorted(s["versoes"]), "segundos": round(s["segundos"])}


def itens(nome: str, banco: Banco) -> list[dict]:
    saida = []
    for chave, _, braco, r in respostas(banco):
        f, q = r["final"], r["final"].get("resposta") or {}
        comum = {"modelo": nome, "braco": braco, "caso": chave}
        saida += [comum | {"tipo": "contrária", "direcao": f["direcao_1h"], "decisao": f["decisao"], "evidencia": x.get("evidencia"), "efeito": x.get("efeito"), "responde_com": x.get("responde_com"), "explicacao": x.get("porque")} for x in q.get("contrarias") or []]
        saida.append(comum | {"tipo": "tese", "direcao": f["direcao_1h"], "decisao": f["decisao"], "plano": (f.get("plano") or {}).get("id"), "motivo_espera": f["motivo_espera"], "tese": q.get("tese"), "gatilho": q.get("gatilho"), "contexto": q.get("contexto")})
    return saida


def main() -> None:
    abertos = {n: Banco(p, so_leitura=True) for n, p in bancos().items()}
    if sys.argv[1:] == ["fichas"]:
        visiveis, chave = embaralhar([x for n, b in abertos.items() if n != "ensaio3-original" for x in itens(n, b)], SEMENTE)  # idêntico à repetição: duplicatas revelariam o Qwen
        (PASTA / "fichas.json").write_text(json.dumps(visiveis, ensure_ascii=False, indent=1))
        (PASTA / "chave.json").write_text(json.dumps(chave, ensure_ascii=False))
        print(len(visiveis), "fichas")
        return
    for nome, b in abertos.items():
        print("##", nome, json.dumps(operacao(b), ensure_ascii=False))
        if nome != "ensaio3-original" or len(abertos) == 1:
            print(json.dumps(resumo(b), ensure_ascii=False))


if __name__ == "__main__":
    main()
