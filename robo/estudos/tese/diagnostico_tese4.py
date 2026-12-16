"""Diagnóstico da tese.4: muda um fator por vez sobre casos novos do gravador (diagnostico_tese4.md). Não é versão nova; nada é integrado.

    python estudos/tese/diagnostico_tese4.py rodar <cópia do banco do gravador>
    python estudos/tese/diagnostico_tese4.py resumo

Respostas em dados/tese/diagnostico_tese4.jsonl (fora do Git); retoma de onde parou.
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
from mneme.quadro import tese as t3  # noqa: E402
from mneme.quadro import tese4 as t4  # noqa: E402

DESTINO = RAIZ / "dados" / "tese" / "diagnostico_tese4.jsonl"
CASOS = RAIZ / "dados" / "tese" / "casos_c.json"
URL = os.getenv("MNEME_LLM_URL", "http://127.0.0.1:11434")
MODELO = "qwen3:8b"
DESDE = "2026-12-16T22:00:00+00:00"
VARIANTES = ("base", "raciocinio", "tese_primeiro", "definicoes")

DEFINICOES = """
Definições usadas nos fatos:
- lateral: o tempo está em range medido; não aponta para cima nem para baixo.
- indefinida: não há leitura de tendência nesse tempo; não é sinal de nada.
- neutra (sem direção): a evidência não favorece nenhum lado.
- conflito: só existe entre uma evidência de alta e uma de baixa. Lateral contra alta não é conflito.
Um tempo lateral pesa contra uma tese de tendência, mas não é a favor do lado oposto: cite-o na tese, não nas listas."""
TESE_PRIMEIRO = "\nEscreva primeiro o campo tese (item 7) e só depois os demais campos."


def casos(banco: str | None) -> list[dict]:
    if not CASOS.exists():
        con = sqlite3.connect(f"file:{banco}?mode=ro", uri=True)
        linhas = con.execute("select id, ativo, momento, dossie, niveis, planos from teses where versao='tese.2' and momento > ? order by momento, ativo",
                             (DESDE,)).fetchall()
        CASOS.write_text(json.dumps([{"caso": i, "id": r[0], "ativo": r[1], "momento": r[2], "dossie": r[3], "niveis": json.loads(r[4]),
                                      "planos": json.loads(r[5]), "ids": re.findall(r"^(E\d+):", r[3], flags=re.M)} for i, r in enumerate(linhas)],
                                    ensure_ascii=False), encoding="utf-8")
    return json.loads(CASOS.read_text(encoding="utf-8"))


def pedido(variante: str, c: dict) -> tuple[str, dict, bool]:
    condicoes = t4.fatos(c["dossie"], c["niveis"], c["planos"])["condicoes"]
    esquema = t4.esquema_resposta(c["ids"], c["planos"], c["niveis"], condicoes)
    sistema = t4.SISTEMA
    if variante == "tese_primeiro":
        props = esquema["properties"]
        esquema = esquema | {"properties": {"tese": props["tese"], **{k: v for k, v in props.items() if k != "tese"}},
                             "required": ["tese", *[k for k in esquema["required"] if k != "tese"]]}
        sistema += TESE_PRIMEIRO
    if variante == "definicoes":
        sistema += DEFINICOES
    return sistema, esquema, variante == "raciocinio"


def chamar(cliente: httpx.Client, sistema: str, usuario: str, esquema: dict, pensar: bool) -> tuple[dict, str]:
    opcoes = {"temperature": 0, "num_ctx": 8192 if not pensar else 16384, "seed": 0} | ({"num_predict": 6000} if pensar else {})
    r = cliente.post(f"{URL}/api/chat", json={"model": MODELO, "stream": False, "think": pensar, "format": esquema, "options": opcoes,
                                              "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}]})
    r.raise_for_status()
    msg = r.json()["message"]
    return json.loads(msg["content"]), msg.get("thinking", "") or ""


def _esperar(pensar: bool) -> None:
    while not (20 <= datetime.now().minute < (50 if pensar else 60) or (not pensar and datetime.now().minute < 3)):
        time.sleep(30)


def rodar(banco: str | None) -> None:
    feitos = {(x["caso"], x["variante"]) for x in map(json.loads, DESTINO.read_text(encoding="utf-8").splitlines())} if DESTINO.exists() else set()
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    cliente = httpx.Client(timeout=1800)
    for c in casos(banco):
        dossie = t4.montar_dossie(c["dossie"], c["niveis"], c["planos"])
        for variante in VARIANTES:
            if (c["caso"], variante) in feitos:
                continue
            sistema, esquema, pensar = pedido(variante, c)
            _esperar(pensar)
            inicio, resposta, raciocinio, aceita, motivo = time.monotonic(), None, "", False, ""
            try:
                resposta, raciocinio = chamar(cliente, sistema, f"<evidencias>\n{dossie}\n</evidencias>", esquema, pensar)
                aceita, motivo = t4.verificar(resposta, c["ids"], c["planos"], c["niveis"], c["dossie"])
            except Exception as erro:
                motivo = f"{type(erro).__name__}: {erro}"[:200]
            linha = {"caso": c["caso"], "variante": variante, "segundos": round(time.monotonic() - inicio, 1), "aceita": aceita, "motivo": motivo,
                     "resposta": resposta, "raciocinio": raciocinio}
            with DESTINO.open("a", encoding="utf-8") as f:
                f.write(json.dumps(linha, ensure_ascii=False) + "\n")
            print(c["caso"], variante, linha["segundos"], aceita, motivo, flush=True)


# --- medidas ----------------------------------------------------------------------------------------------------------------------

_NEGA_CONFLITO = re.compile(r"\b(?:sem|não há|nao ha|nenhum|falta de|ausência de)\s+(?:\w+\s+){0,2}conflit", re.I)
_TEMPO_NEUTRO = re.compile(r"(?:H4|H1|M15|M5): tendencia=(?:lateral|indefinida)")


def medir_resposta(r: dict, c: dict) -> dict:
    f = t4.fatos(c["dossie"], c["niveis"], c["planos"])
    ev, h = t4._evidencias(c["dossie"]), r.get("hipoteses") or {}
    listas = {(a, b): set((h.get(a) or {}).get(b) or []) for a in t4.DIRECIONAIS for b in ("a_favor", "contra")}
    neutros = [i for i, txt in ev.items() if _TEMPO_NEUTRO.match(txt)]
    postos = [i for i in neutros if any(i in s for s in listas.values())]
    contra_duas = [i for i in ev if i in listas[("alta", "contra")] and i in listas[("baixa", "contra")]]
    tese, conflitos = str(r.get("tese", "")), r.get("conflitos") or []
    incoerente = bool(_NEGA_CONFLITO.search(tese) and conflitos) or bool(re.search(r"conflit", tese, re.I) and not _NEGA_CONFLITO.search(tese) and not conflitos)
    return {"neutros": len(neutros), "postos": len(postos), "contra_duas": len(contra_duas),
            "espelho": listas[("alta", "a_favor")] == listas[("baixa", "contra")] and listas[("alta", "contra")] == listas[("baixa", "a_favor")],
            "falsa": bool(t4.auditar(r, c["dossie"], c["niveis"], c["planos"], "tese.4")),
            "numeros": len(t3._numeros(tese) & t3._numeros(t4.montar_dossie(c["dossie"], c["niveis"], c["planos"])) - {float(i) for i in range(25)}),
            "eids": len(re.findall(r"\bE\d+\b", tese)), "incoerente": incoerente}


def resumo() -> dict:
    cs = {c["caso"]: c for c in casos(None)}
    linhas = {(x["caso"], x["variante"]): x for x in map(json.loads, DESTINO.read_text(encoding="utf-8").splitlines())}
    saida = {}
    for v in VARIANTES:
        xs = [x for (_, vv), x in sorted(linhas.items()) if vv == v]
        ms = [medir_resposta(x["resposta"], cs[x["caso"]]) for x in xs if x["resposta"]]
        if not xs:
            continue
        saida[v] = {"respostas": len(xs), "falhas_de_execucao": sum(not x["resposta"] for x in xs),
                    "M1_neutros_postos": f"{sum(m['postos'] for m in ms)}/{sum(m['neutros'] for m in ms)}",
                    "M1_respostas_com_neutro_posto": sum(m["postos"] > 0 for m in ms),
                    "M2_contra_as_duas": sum(m["contra_duas"] for m in ms), "M3_espelhadas": sum(m["espelho"] for m in ms),
                    "M4_aceitas": sum(x["aceita"] for x in xs), "M5_com_falsa": sum(m["falsa"] for m in ms),
                    "M6_numeros_por_tese": round(statistics.mean(m["numeros"] for m in ms), 2) if ms else None,
                    "M6_eids_por_tese": round(statistics.mean(m["eids"] for m in ms), 2) if ms else None,
                    "M7_incoerentes": sum(m["incoerente"] for m in ms),
                    "M8_segundos": round(statistics.mean(x["segundos"] for x in xs), 1),
                    "recusas": sorted({x["motivo"][:70] for x in xs if not x["aceita"]})}
    return saida


if __name__ == "__main__":
    if sys.argv[1:2] == ["resumo"]:
        print(json.dumps(resumo(), ensure_ascii=False, indent=1))
    elif sys.argv[1:2] == ["rodar"]:
        rodar(sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        sys.exit(__doc__)
