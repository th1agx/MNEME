"""Cliente local do estudo D1, com teto de saída, contagem de tokens e raciocínio opcional por chamada."""

from __future__ import annotations

import json
import os
import time

import httpx

MODELO = "qwen3:8b"
CONTEXTO = 12_288
URL = os.getenv("MNEME_LLM_URL", "http://127.0.0.1:11434")


class Cliente:
    def __init__(self, modelo: str = MODELO, url: str = URL, cliente: httpx.Client | None = None, ao_pensar=None):
        self.modelo, self.url = modelo, url.rstrip("/")
        self.http = cliente or httpx.Client(timeout=900)
        self.ao_pensar = ao_pensar  # recebe (raciocínio, resposta) parciais; só muda a forma de entrega

    def _chamar(self, corpo: dict) -> dict:
        if self.ao_pensar is None:
            r = self.http.post(f"{self.url}/api/chat", json=corpo)
            r.raise_for_status()
            return r.json()
        raciocinio, texto, j = "", "", {}
        with self.http.stream("POST", f"{self.url}/api/chat", json=corpo | {"stream": True}) as r:
            r.raise_for_status()
            for linha in r.iter_lines():
                if linha.strip():
                    j = json.loads(linha)
                    m = j.get("message") or {}
                    raciocinio, texto = raciocinio + (m.get("thinking") or ""), texto + (m.get("content") or "")
                    self.ao_pensar(raciocinio, texto)
        return j | {"message": {"content": texto, "thinking": raciocinio}}

    def pedir(self, mensagens: list[dict], esquema: dict, teto: int, raciocinar: bool) -> dict:
        """Uma chamada. `dados` é None quando a resposta veio cortada ou fora do JSON."""
        inicio = time.monotonic()
        corpo = {"model": self.modelo, "stream": False, "think": raciocinar, "format": esquema, "keep_alive": "10m", "messages": mensagens,
                 "options": {"temperature": 0, "seed": 0, "num_ctx": CONTEXTO, "num_predict": teto}}
        j = self._chamar(corpo)
        texto = j["message"].get("content") or ""
        try:
            dados = json.loads(texto)
        except json.JSONDecodeError:
            dados = None
        return {"dados": dados if isinstance(dados, dict) else None, "texto": texto, "raciocinio": j["message"].get("thinking") or "", "tokens": j.get("eval_count", 0),
                "tokens_lidos": j.get("prompt_eval_count", 0), "cortada": j.get("done_reason") == "length", "segundos": round(time.monotonic() - inicio, 1)}
