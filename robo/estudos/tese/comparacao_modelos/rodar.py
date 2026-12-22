"""Roda um modelo nos 12 dossiês do ensaio 3. Uso, na pasta robo/:

    caffeinate -i uv run python estudos/tese/comparacao_modelos/rodar.py qwen3-8b

Não envia ordem. Pode ser interrompido: continua do ponto em que parou. Só o modelo local espera o horário do gravador.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path[0] = str(Path(__file__).resolve().parents[1])
    sys.path.insert(1, str(Path(__file__).resolve().parents[3]))

import httpx  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

from comparacao_modelos.clientes import Gemini, SemAcesso  # noqa: E402
from debate.banco import agora  # noqa: E402
from debate.llm import URL, Cliente  # noqa: E402
from debate.rodar import ClienteQueEspera  # noqa: E402
from debate_v3.banco import PASTA as PASTA_V3  # noqa: E402
from debate_v3.banco import Banco  # noqa: E402
from debate_v3.rodar import BRACOS, impressao  # noqa: E402

PASTA = PASTA_V3.parent / "comparacao_modelos"
RAIZ = Path(__file__).resolve().parents[4]
LOCAIS = {"qwen3-8b": "qwen3:8b", "qwen3.5-9b": "qwen3.5:9b"}
REMOTOS = {"gemma-4-31b": "gemma-4-31b-it", "gemini-helium": "gemini-helium", "gemini-3.8-flash": "gemini-3.8-flash"}
NIVEIS = {"gemma-4-31b": "high"}  # o padrão dele é não raciocinar (Adendo 1 do PROTOCOLO.md)


def copiar_casos(banco: Banco) -> list[str]:
    """Copia os dossiês byte a byte e confere a cópia com a origem."""
    origem = Banco(so_leitura=True).con.execute("SELECT * FROM casos ORDER BY momento, ativo").fetchall()
    with banco.con:
        banco.con.executemany("INSERT OR IGNORE INTO casos VALUES (?, ?, ?, ?, ?, ?)", [tuple(l) for l in origem])
    digerir = lambda linhas: {l["id"]: hashlib.sha256(l["dossie"].encode()).hexdigest() for l in linhas}
    if len(origem) != 12 or digerir(origem) != digerir(banco.con.execute("SELECT * FROM casos").fetchall()):
        raise SystemExit("Os dossiês copiados não são os 12 do ensaio 3.")
    return [l["id"] for l in origem]


def recursos() -> str:
    memoria = [{"modelo": m["name"], "gb": round(m["size"] / 1e9, 2)} for m in httpx.get(f"{URL}/api/ps", timeout=10).json()["models"]]
    troca = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True).stdout.strip()
    return json.dumps({"ollama": memoria, "troca": troca}, ensure_ascii=False)


def criar_cliente(nome: str):
    if nome in LOCAIS:
        return Cliente(LOCAIS[nome])
    load_dotenv(RAIZ / ".env")
    chave = os.getenv("GEMINI_API_KEY", "").strip()
    if not chave:
        raise SystemExit("Falta GEMINI_API_KEY no .env da raiz.")
    cliente = Gemini(REMOTOS[nome], chave)
    cliente.nivel = NIVEIS.get(nome)
    return cliente


def rodar(nome: str) -> None:
    if impressao() != json.loads((PASTA_V3 / "impressao.json").read_text()):
        raise SystemExit("O código do ensaio 3 mudou: a comparação não seria com as mesmas regras.")
    base = criar_cliente(nome)
    banco = Banco(PASTA / f"{nome}.db")
    casos = copiar_casos(banco)
    for i, chave in enumerate(casos):
        d, feitos = banco.dossie(chave), banco.respostas(chave)
        avisar = lambda etapa, texto="": banco.etapa(chave, etapa, texto)
        cliente = ClienteQueEspera(base, lambda: avisar("pausa", "espera o horário do gravador oficial")) if nome in LOCAIS else base
        for braco in ("debate", "unico") if i % 2 == 0 else ("unico", "debate"):
            if braco in feitos:
                continue
            try:
                banco.resposta(chave, braco, BRACOS[braco](d, cliente, avisar), agora())
            except SemAcesso as e:
                avisar("sem acesso", str(e))
                raise SystemExit(f"Parou em {i + 1}/{len(casos)} {braco}: {e}") from None
            if nome in LOCAIS:
                avisar("recursos", recursos())
        print(f"{agora():%H:%M:%S} {i + 1}/{len(casos)} {chave}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in LOCAIS | REMOTOS:
        raise SystemExit("Modelos: " + ", ".join(LOCAIS | REMOTOS))
    rodar(sys.argv[1])
