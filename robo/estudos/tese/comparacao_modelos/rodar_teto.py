"""Adendo 3: Qwen3.5 9B com teto de 32.768 tokens nas chamadas com raciocínio, em 2 casos. Uso, na pasta robo/:

    caffeinate -i uv run python estudos/tese/comparacao_modelos/rodar_teto.py

Não envia ordem. Espera o horário do gravador. Continua do ponto em que parou.
"""

from __future__ import annotations

import json
import sys

import httpx
from pathlib import Path

if __name__ == "__main__":
    sys.path[0] = str(Path(__file__).resolve().parents[1])
    sys.path.insert(1, str(Path(__file__).resolve().parents[3]))

from debate.banco import agora  # noqa: E402
from debate.llm import Cliente  # noqa: E402

MODELO, TETO, CONTEXTO, ESPERA = "qwen3.5:9b", 32_768, 40_960, 3600  # espera em segundos (Adendo 3)
CASOS = ("ensaio3|BTCUSDT|2025-01-20T06:45:00+00:00", "ensaio3|ETHUSDT|2025-01-20T06:45:00+00:00")  # escolhidos antes (Adendo 3)


class ClienteTeto(Cliente):
    """O mesmo cliente local; só troca o teto das chamadas com raciocínio e o tamanho do contexto."""

    def __init__(self, modelo: str, teto: int, contexto: int, **kw):
        super().__init__(modelo, **kw)
        self.teto, self.contexto = teto, contexto

    def _enviar(self, corpo: dict) -> dict:
        return super()._chamar(corpo)

    def _chamar(self, corpo: dict) -> dict:
        opcoes = corpo["options"] | {"num_ctx": self.contexto} | ({"num_predict": self.teto} if corpo["think"] else {})
        return self._enviar(corpo | {"options": opcoes})


def rodar() -> None:
    from comparacao_modelos.rodar import PASTA, copiar_casos, recursos
    from debate.rodar import ClienteQueEspera
    from debate_v3.banco import PASTA as PASTA_V3
    from debate_v3.banco import Banco
    from debate_v3.rodar import BRACOS, impressao

    if impressao() != json.loads((PASTA_V3 / "impressao.json").read_text()):
        raise SystemExit("O código do ensaio 3 mudou: a comparação não seria com as mesmas regras.")
    banco = Banco(PASTA / "qwen3.5-9b-teto32k.db")
    copiar_casos(banco)
    base = ClienteTeto(MODELO, TETO, CONTEXTO, cliente=httpx.Client(timeout=ESPERA))
    for i, chave in enumerate(CASOS):
        d, feitos = banco.dossie(chave), banco.respostas(chave)
        avisar = lambda etapa, texto="", chave=chave: banco.etapa(chave, etapa, texto)
        cliente = ClienteQueEspera(base, lambda: avisar("pausa", "espera o horário do gravador oficial"))
        for braco in ("debate", "unico") if i % 2 == 0 else ("unico", "debate"):
            if braco not in feitos:
                banco.resposta(chave, braco, BRACOS[braco](d, cliente, avisar), agora())
                avisar("recursos", recursos())
        print(f"{agora():%H:%M:%S} {i + 1}/{len(CASOS)} {chave}", flush=True)


if __name__ == "__main__":
    rodar()
