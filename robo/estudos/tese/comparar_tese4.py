"""Compara a tese.3 e a tese.4 nos mesmos casos, pelo pré-registro em registro_tese4.md. Mede o texto, não o resultado de operação.

    python estudos/tese/comparar_tese4.py rodar [caminho de uma cópia do banco do gravador]
    python estudos/tese/comparar_tese4.py resumo

Conjunto A: as 12 situações fixas. Conjunto B (opcional): os dossiês da tese.2 numa cópia do banco do gravador oficial (nunca o original).
Entre o minuto 4 e o 20 de cada hora a rodada pausa, para não atrasar o gravador oficial. As respostas vão para
dados/tese/comparacao_tese4.jsonl (fora do Git); a rodada retoma de onde parou.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).parent))
from comparar import SITUACOES, na_versao_atual  # noqa: E402

from mneme.analista import ClienteLLM  # noqa: E402
from mneme.quadro import tese as t3  # noqa: E402
from mneme.quadro import tese4 as t4  # noqa: E402

DESTINO = RAIZ / "dados" / "tese" / "comparacao_tese4.jsonl"
CASOS_B = RAIZ / "dados" / "tese" / "casos_b.json"
URL = os.getenv("MNEME_LLM_URL", "http://127.0.0.1:11434")
MODELO = "qwen3:8b"


def casos_a() -> list[dict]:
    return [na_versao_atual(c) | {"conjunto": "A", "caso": i} for i, c in enumerate(json.loads(SITUACOES.read_text(encoding="utf-8")))]


def casos_b(banco: str | None) -> list[dict]:
    """Os dossiês da tese.2 do gravador, com a resposta gravada, congelados em casos_b.json na primeira leitura."""
    if not CASOS_B.exists():
        if not banco:
            return []
        con = sqlite3.connect(f"file:{banco}?mode=ro", uri=True)
        linhas = con.execute("select id, ativo, momento, dossie, niveis, planos, resposta from teses where versao='tese.2' order by momento, ativo").fetchall()
        casos = [{"conjunto": "B", "caso": i, "id": r[0], "ativo": r[1], "momento": r[2], "dossie": r[3], "niveis": json.loads(r[4]),
                  "planos": json.loads(r[5]), "ids": re.findall(r"^(E\d+):", r[3], flags=re.M), "resposta_tese2": json.loads(r[6]) if r[6] else None}
                 for i, r in enumerate(linhas)]
        CASOS_B.write_text(json.dumps(casos, ensure_ascii=False), encoding="utf-8")
    return json.loads(CASOS_B.read_text(encoding="utf-8"))


def _esperar_gravador() -> None:
    while 4 <= datetime.now().minute < 20:
        time.sleep(30)


def responder(cliente: ClienteLLM, versao: str, c: dict) -> tuple[dict, bool, str]:
    if versao == "tese.3":
        resposta = cliente.json(t3.SISTEMA, f"<evidencias>\n{c['dossie']}\n</evidencias>", t3.esquema_resposta(c["ids"], c["planos"], c["niveis"]))
        return resposta, *t3.verificar(resposta, c["ids"], c["planos"], c["niveis"], c["dossie"])
    condicoes = t4.fatos(c["dossie"], c["niveis"], c["planos"])["condicoes"]
    dossie = t4.montar_dossie(c["dossie"], c["niveis"], c["planos"])
    resposta = cliente.json(t4.SISTEMA, f"<evidencias>\n{dossie}\n</evidencias>", t4.esquema_resposta(c["ids"], c["planos"], c["niveis"], condicoes))
    return resposta, *t4.verificar(resposta, c["ids"], c["planos"], c["niveis"], c["dossie"])


def rodar(banco: str | None) -> None:
    feitos = set()
    if DESTINO.exists():
        feitos = {(x["conjunto"], x["caso"], x["versao"]) for x in map(json.loads, DESTINO.read_text(encoding="utf-8").splitlines())}
    cliente = ClienteLLM(MODELO, URL, httpx.Client(timeout=900), contexto=8192)
    for c in casos_a() + casos_b(banco):
        for versao in ("tese.3", "tese.4"):
            if (c["conjunto"], c["caso"], versao) in feitos:
                continue
            _esperar_gravador()
            inicio, resposta, aceita, motivo = time.monotonic(), None, False, ""
            try:
                resposta, aceita, motivo = responder(cliente, versao, c)
            except Exception as erro:
                motivo = f"{type(erro).__name__}: {erro}"[:200]
            linha = {"conjunto": c["conjunto"], "caso": c["caso"], "versao": versao, "modelo": MODELO, "segundos": round(time.monotonic() - inicio, 1),
                     "aceita": aceita, "motivo": motivo, "resposta": resposta}
            with DESTINO.open("a", encoding="utf-8") as f:
                f.write(json.dumps(linha, ensure_ascii=False) + "\n")
            print(c["conjunto"], c["caso"], versao, linha["segundos"], aceita, motivo, flush=True)


# --- medidas do pré-registro -------------------------------------------------------------------------------------------------------

def citadas(resposta: dict, versao: str) -> set[str]:
    if versao in ("tese.2", "tese.3"):
        return set(resposta.get("a_favor") or []) | set(resposta.get("contra") or [])
    hip = resposta.get("hipoteses") or {}
    return {i for h in hip.values() if isinstance(h, dict) for lado in h.values() for i in lado} | {i for p in resposta.get("conflitos") or [] for i in p}


def cita_numero(resposta: dict, c: dict) -> bool:
    return bool(t3._numeros(str(resposta.get("tese", ""))) & t3._numeros(t4.montar_dossie(c["dossie"], c["niveis"], c["planos"])) - {float(i) for i in range(25)})


def invalidacao_valida(resposta: dict, c: dict) -> bool:
    nivel = next((n for n in c["niveis"] if n["id"] == resposta.get("invalidacao")), None)
    if nivel is None:
        return False
    plano = next((p for p in c["planos"] if p["id"] == resposta.get("plano")), None)
    if plano:
        return plano["lado"] * (plano["entrada"] - nivel["preco"]) > 0 and plano["lado"] * (nivel["preco"] - plano["stop"]) >= 0
    preco = t4.fatos(c["dossie"], c["niveis"], c["planos"])["preco"]
    return {"alta": 1, "baixa": -1}.get(resposta.get("cenario"), 0) * (preco - nivel["preco"]) >= 0


def medir(linhas: list[dict], casos: dict) -> dict:
    por = []
    for x in linhas:
        c, r = casos[x["caso"]], x["resposta"]
        falsas = t4.auditar(r, c["dossie"], c["niveis"], c["planos"], "tese.3" if x["versao"] in ("tese.2", "tese.3") else "tese.4") if r else []
        por.append({"aceita": x["aceita"], "falsas": falsas, "u2": len(citadas(r, x["versao"])) if r else 0,
                    "u3": bool(r) and cita_numero(r, c), "u4": bool(r) and invalidacao_valida(r, c),
                    "plano": (r or {}).get("plano"), "segundos": x.get("segundos")})
    tipos = {}
    for p in por:
        for f in p["falsas"]:
            tipos[f["tipo"]] = tipos.get(f["tipo"], 0) + 1
    segundos = [p["segundos"] for p in por if p["segundos"] is not None]
    return {"casos": len(por), "aceitas": sum(p["aceita"] for p in por),
            "falsas_total": sum(len(p["falsas"]) for p in por), "falsas_por_tipo": tipos,
            "respostas_com_falsa": sum(bool(p["falsas"]) for p in por),
            "falsas_entre_aceitas": sum(len(p["falsas"]) for p in por if p["aceita"]),
            "U1_aproveitaveis": sum(p["aceita"] and not p["falsas"] for p in por),
            "U2_mediana_evidencias": statistics.median([p["u2"] for p in por]) if por else 0,
            "U3_cita_numero": sum(p["u3"] for p in por), "U4_invalidacao_valida": sum(p["u4"] for p in por),
            "aguardar": sum(p["plano"] == "aguardar" for p in por if p["aceita"]),
            "operar": sum(p["plano"] not in (None, "aguardar") for p in por if p["aceita"]),
            "segundos_medios": round(statistics.mean(segundos), 1) if segundos else None}


def resumo() -> dict:
    linhas = [json.loads(x) for x in DESTINO.read_text(encoding="utf-8").splitlines()]
    saida = {}
    for conjunto, casos in (("A", casos_a()), ("B", casos_b(None))):
        if not casos:
            continue
        indice = {c["caso"]: c for c in casos}
        ultimas = {(x["caso"], x["versao"]): x for x in linhas if x["conjunto"] == conjunto}
        for versao in ("tese.3", "tese.4"):
            saida[f"{conjunto} {versao}"] = medir([x for (_, v), x in sorted(ultimas.items()) if v == versao], indice)
        if conjunto == "B":  # referência extra: o que o gravador oficial gravou
            gravadas = [{"caso": c["caso"], "versao": "tese.2", "aceita": None, "resposta": c["resposta_tese2"], "segundos": None} for c in casos]
            for g in gravadas:
                g["aceita"] = bool(g["resposta"]) and t3.verificar(g["resposta"], indice[g["caso"]]["ids"], indice[g["caso"]]["planos"],
                                                                     indice[g["caso"]]["niveis"], indice[g["caso"]]["dossie"])[0]
            saida["B tese.2 gravada (conferida pela tese.3)"] = medir(gravadas, indice)
    return saida


if __name__ == "__main__":
    if sys.argv[1:2] == ["resumo"]:
        print(json.dumps(resumo(), ensure_ascii=False, indent=1))
    elif sys.argv[1:2] == ["rodar"]:
        rodar(sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        sys.exit(__doc__)
