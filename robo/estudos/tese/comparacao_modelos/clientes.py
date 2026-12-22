"""Clientes dos modelos comparados, com a mesma interface de `debate.llm.Cliente`. A resposta do modelo é sempre dado."""

from __future__ import annotations

import json
import time

import httpx

TETO_REMOTO = 32_768
ESPERAS = (20, 40, 60, 120, 120)
URL = "https://generativelanguage.googleapis.com/v1beta/models"


class SemAcesso(RuntimeError):
    """O serviço recusou ou a cota acabou. O programa para e pode continuar depois."""


class Gemini:
    nivel: str | None = None  # nível de raciocínio onde o Qwen raciocina; None usa o padrão do modelo

    def __init__(self, modelo: str, chave: str, cliente: httpx.Client | None = None, dormir=time.sleep):
        self.modelo, self.http, self.dormir = modelo, cliente or httpx.Client(timeout=600), dormir
        self._cabecalho = {"x-goog-api-key": chave}

    def _enviar(self, corpo: dict) -> tuple[dict, list[dict], float]:
        falhas = []
        for espera in (*ESPERAS, None):
            inicio = time.monotonic()
            try:
                r = self.http.post(f"{URL}/{self.modelo}:generateContent", json=corpo, headers=self._cabecalho)
                codigo = r.status_code
                if codigo == 200:
                    return r.json(), falhas, time.monotonic() - inicio
                texto = str((r.json().get("error") or {}).get("message", ""))[:400] if "json" in r.headers.get("content-type", "") else r.text[:200]
            except httpx.TransportError as e:
                codigo, texto = 0, type(e).__name__
            falhas.append({"codigo": codigo, "texto": texto, "espera": espera})
            if espera is None or codigo not in (0, 429, 500, 502, 503, 504):
                break
            self.dormir(espera)
        raise SemAcesso(f"{self.modelo}: {falhas[-1]['codigo']} {falhas[-1]['texto']}")

    def pedir(self, mensagens: list[dict], esquema: dict, teto: int, raciocinar: bool) -> dict:
        """`teto` é o limite do Qwen: aqui não corta, só fica registrado (ver PROTOCOLO.md)."""
        pensar = {"includeThoughts": True} | (({"thinkingLevel": self.nivel} if self.nivel else {}) if raciocinar else {"thinkingLevel": "minimal"})
        corpo = {"systemInstruction": {"parts": [{"text": m["content"]} for m in mensagens if m["role"] == "system"]},
                 "contents": [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in mensagens if m["role"] != "system"],
                 "generationConfig": {"temperature": 0, "seed": 0, "maxOutputTokens": TETO_REMOTO, "responseMimeType": "application/json", "responseJsonSchema": esquema, "thinkingConfig": pensar}}
        j, falhas, segundos = self._enviar(corpo)
        candidato, uso = (j.get("candidates") or [{}])[0], j.get("usageMetadata") or {}
        partes = (candidato.get("content") or {}).get("parts") or []
        texto = "".join(p.get("text", "") for p in partes if not p.get("thought"))
        try:
            dados = json.loads(texto)
        except json.JSONDecodeError:
            dados = None
        pensados = uso.get("thoughtsTokenCount", 0)
        return {"dados": dados if isinstance(dados, dict) else None, "texto": texto, "raciocinio": "".join(p.get("text", "") for p in partes if p.get("thought")),
                "tokens": uso.get("candidatesTokenCount", 0) + pensados, "tokens_raciocinio": pensados, "tokens_lidos": uso.get("promptTokenCount", 0), "cortada": candidato.get("finishReason") == "MAX_TOKENS",
                "segundos": round(segundos, 1), "fim": candidato.get("finishReason"), "versao": j.get("modelVersion"), "teto_qwen": teto, "falhas": falhas}
