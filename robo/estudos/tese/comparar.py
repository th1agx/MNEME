"""Compara modelos na tese em sombra, todos sobre as mesmas situações fixas (situacoes.json). Mede o texto, não o resultado de operação.

    ollama pull qwen3:8b
    python estudos/tese/comparar.py qwen3:8b            # pode passar vários modelos
    python estudos/tese/comparar.py --resumo

As respostas vão para dados/tese/comparacao.jsonl (fora do Git). O servidor do modelo é MNEME_LLM_URL (padrão: o Ollama desta máquina).
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
from mneme.analista import ClienteLLM  # noqa: E402
from mneme.quadro import tese as t  # noqa: E402

SITUACOES = Path(__file__).with_name("situacoes.json")
DESTINO = RAIZ / "dados" / "tese" / "comparacao.jsonl"
URL = os.getenv("MNEME_LLM_URL", "http://127.0.0.1:11434")


def na_versao_atual(c: dict) -> dict:
    """As situações foram guardadas na tese.1. Aqui só os níveis ganham a distância em ATR que a versão atual mostra; as evidências são as mesmas."""
    preco = float(re.search(r"^preço: ([\d.]+)", c["dossie"], re.M)[1])
    atr = float(re.search(r"\(ATR H1\): ([\d.]+)", c["dossie"])[1])
    if re.search(r"^N\d+: [\d.]+ \(", c["dossie"], re.M):  # já está na versão atual
        return c
    dossie = re.sub(r"^(N\d+): ([\d.]+) - ", lambda m: f"{m[1]}: {m[2]} ({(float(m[2]) - preco) / atr:+.1f} ATR) - ", c["dossie"], flags=re.M)
    return c | {"dossie": dossie}


def rodar(modelos: list[str]) -> None:
    casos = [na_versao_atual(c) for c in json.loads(SITUACOES.read_text(encoding="utf-8"))]
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    for modelo in modelos:
        cliente = ClienteLLM(modelo, URL, httpx.Client(timeout=900), contexto=8192)
        for i, c in enumerate(casos):
            inicio, resposta, aceita, motivo = time.monotonic(), None, False, ""
            try:
                resposta = cliente.json(t.SISTEMA, f"<evidencias>\n{c['dossie']}\n</evidencias>", t.esquema_resposta(c["ids"], c["planos"], c["niveis"]))
                aceita, motivo = t.verificar(resposta, c["ids"], c["planos"], c["niveis"], c["dossie"])
            except Exception as erro:
                motivo = f"{type(erro).__name__}: {erro}"[:200]
            linha = {"modelo": modelo, "versao": t.VERSAO, "caso": i, "segundos": round(time.monotonic() - inicio, 1), "aceita": aceita,
                     "motivo": motivo, "resposta": resposta}
            with DESTINO.open("a", encoding="utf-8") as f:
                f.write(json.dumps(linha, ensure_ascii=False) + "\n")
            print(modelo, i, linha["segundos"], aceita, motivo, flush=True)


def resumo() -> None:
    casos = json.loads(SITUACOES.read_text(encoding="utf-8"))
    linhas = [json.loads(x) for x in DESTINO.read_text(encoding="utf-8").splitlines()]
    for modelo in dict.fromkeys(x["modelo"] for x in linhas):
        ultimas = list({x["caso"]: x for x in linhas if x["modelo"] == modelo}.values())
        boas = [x for x in ultimas if x["aceita"]]
        h4 = [x for x in ultimas if x["resposta"] and casos[x["caso"]]["h4"] in t.ESTADOS_LEITURA]
        print(modelo, json.dumps({
            "casos": len(ultimas), "aceitas": len(boas), "segundos_medios": round(sum(x["segundos"] for x in ultimas) / len(ultimas), 1),
            "recusas": sorted({x["motivo"] for x in ultimas if not x["aceita"]}),
            "cenario_h4_igual_a_regra": f"{sum(x['resposta'].get('cenario_h4') == casos[x['caso']]['h4'] for x in h4)}/{len(h4)}",
            "aguardar": sum(x["resposta"]["plano"] == "aguardar" for x in boas),
            "compra": sum(x["resposta"]["plano"].startswith("C") for x in boas),
            "venda": sum(x["resposta"]["plano"].startswith("V") for x in boas)}, ensure_ascii=False))


if __name__ == "__main__":
    if sys.argv[1:] == ["--resumo"]:
        resumo()
    else:
        rodar(sys.argv[1:] or ["qwen3:8b"])
