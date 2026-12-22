"""Executa o D1. Uso, na pasta robo/:

    uv run python estudos/tese/debate/rodar.py ensaio2    # 12 casos de abril de 2025, só formato, leitura, tokens e tempo
    uv run python estudos/tese/debate/rodar.py resumo     # o que saiu do ensaio
    uv run python estudos/tese/debate/rodar.py vivo       # demonstração ao vivo, braço A, a cada hora (--uma: um ciclo)
    uv run python estudos/tese/debate/rodar.py rodada     # recusa sem congelamento aceito pelo dono

Não envia ordem. Pausa no horário do gravador oficial, porque os dois usam o mesmo Ollama.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
if __name__ == "__main__":
    sys.path[0] = str(RAIZ / "estudos" / "tese")
    sys.path.insert(1, str(RAIZ))

import pandas as pd  # noqa: E402

from debate import debate as db  # noqa: E402
from debate import dossie as ds  # noqa: E402
from debate.banco import PASTA, Banco, agora  # noqa: E402
from debate.dados import ATIVOS, Binance, Historico  # noqa: E402
from debate.llm import Cliente  # noqa: E402

CONGELADO = PASTA / "congelado.json"
INSTANTES_DO_ENSAIO = ("2025-04-03 09:15", "2025-04-10 14:30", "2025-04-17 20:45", "2025-04-25 03:00")
CODIGO = ("dados.py", "semantica.py", "dossie.py", "debate.py", "llm.py", "simular.py", "banco.py", "rodar.py")
MINUTO_DO_VIVO = 30


def casos_do_ensaio() -> list[tuple[str, pd.Timestamp]]:
    return [(a, pd.Timestamp(m, tz="UTC")) for m in INSTANTES_DO_ENSAIO for a in ATIVOS]


def casos_da_rodada() -> list[tuple[str, pd.Timestamp]]:
    return [(a, m) for m in pd.date_range("2025-05-01", periods=540, freq="735min", tz="UTC") for a in ATIVOS]


def impressao() -> dict[str, str]:
    return {n: hashlib.sha256((Path(__file__).parent / n).read_bytes()).hexdigest() for n in CODIGO}


def conferir_congelamento(caminho: Path = CONGELADO) -> None:
    if not caminho.exists():
        raise PermissionError("A rodada exige o congelamento e o aceite do dono, depois do ensaio.")
    if json.loads(caminho.read_text())["codigo"] != impressao():
        raise PermissionError("O código mudou depois do congelamento.")


def horario_do_gravador(quando: pd.Timestamp) -> bool:
    return quando.minute < 20


def gravador_rodando() -> bool:
    return subprocess.run(["pgrep", "-f", "mneme-gravador/rodar.sh|mneme.quadro.tese_servico"], capture_output=True).returncode == 0


def pode_usar_a_llm() -> bool:
    return not (horario_do_gravador(agora()) or gravador_rodando())


def historico_rodando() -> bool:
    return subprocess.run(["pgrep", "-f", "debate/rodar.py (ensaio|rodada)"], capture_output=True).returncode == 0


class Pensamento:
    """Guarda o que a LLM está escrevendo agora, para o painel mostrar. Um arquivo só, trocado no máximo duas vezes por segundo."""

    def __init__(self, caso: str):
        self.caso, self.etapa, self.ultimo = caso, "", 0.0

    def __call__(self, raciocinio: str, texto: str) -> None:
        if time.monotonic() - self.ultimo < 0.5:
            return
        self.ultimo = time.monotonic()
        temporario = PASTA / "pensando.tmp"
        temporario.write_text(json.dumps({"caso": self.caso, "etapa": self.etapa, "quando": agora().isoformat(), "raciocinio": raciocinio[-6000:], "texto": texto[-3000:]}, ensure_ascii=False))
        temporario.replace(PASTA / "pensando.json")


class ClienteQueEspera:
    """Segura cada chamada enquanto o gravador oficial pode estar usando o Ollama. Uma trava impede dois processos do estudo ao mesmo tempo."""

    def __init__(self, cliente: Cliente, avisar=lambda: None):
        self.cliente, self.avisar, self.esperou = cliente, avisar, 0.0

    def pedir(self, *args, **kw) -> dict:
        inicio, avisou = time.monotonic(), False
        PASTA.mkdir(parents=True, exist_ok=True)
        while True:
            while not pode_usar_a_llm():
                if not avisou:
                    self.avisar()
                    avisou = True
                time.sleep(10)
            with open(PASTA / "ollama.trava", "w") as trava:
                fcntl.flock(trava, fcntl.LOCK_EX)
                if not pode_usar_a_llm():  # a espera pela trava pode ter entrado no horário do gravador
                    continue
                self.esperou += time.monotonic() - inicio
                return self.cliente.pedir(*args, **kw)


def decidir(banco: Banco, fonte, origem: str, ativo: str, momento: pd.Timestamp, bracos: tuple[str, ...]) -> None:
    chave = f"{origem}|{ativo}|{momento.isoformat()}"
    d = banco.dossie(chave)
    if d is None:
        d = ds.montar(ativo, momento, fonte.janela(ativo, momento))
        banco.caso(chave, origem, d)
    feitos = banco.respostas(chave)
    pensamento = Pensamento(chave) if origem == "vivo" else None
    cliente = ClienteQueEspera(Cliente(ao_pensar=pensamento), lambda: banco.etapa(chave, "pausa", "espera o horário do gravador oficial"))
    funcoes = {"debate": db.braco_debate, "unico": db.braco_unico}
    for braco in bracos:
        if braco not in feitos:
            def avisar(etapa: str, texto: str = "") -> None:
                if pensamento:
                    pensamento.etapa = etapa
                banco.etapa(chave, etapa, texto)

            r = funcoes[braco](d, cliente, avisar)
            banco.resposta(chave, braco, r, agora())
    if "regra" not in feitos:
        r = db.braco_regra(d)
        banco.resposta(chave, "regra", {"final": r}, agora())
    banco.etapa(chave, "pronto")


def historico(banco: Banco, origem: str, casos: list) -> None:
    fonte = Historico()
    for i, (ativo, momento) in enumerate(casos):
        decidir(banco, fonte, origem, ativo, momento, ("debate", "unico") if i % 2 == 0 else ("unico", "debate"))
        print(f"{agora():%H:%M:%S} {i + 1}/{len(casos)} {ativo} {momento:%Y-%m-%d %H:%M}", flush=True)


def vivo(banco: Banco, uma: bool) -> None:
    fonte = Binance()
    while True:
        if uma or (agora().minute == MINUTO_DO_VIVO and not historico_rodando()):
            for ativo in ATIVOS:
                time.sleep(3 if agora().second < 3 else 0)
                try:
                    decidir(banco, fonte, "vivo", ativo, agora().floor("5min"), ("debate",))
                except Exception as erro:  # uma falha de rede não derruba a demonstração; fica registrada
                    banco.etapa(f"vivo|{ativo}", "falha", f"{type(erro).__name__}: {erro}"[:200])
                    print(f"{agora():%H:%M:%S} falha em {ativo}: {erro}", flush=True)
        if uma:
            return
        time.sleep(15)


def resumo(banco: Banco, origem: str = "ensaio") -> pd.DataFrame:
    """Formato, tokens, tempo e decisões. Não lê nenhum preço posterior ao instante."""
    linhas = []
    for l in banco.con.execute("SELECT id, ativo, momento FROM casos WHERE origem = ? ORDER BY momento, ativo", (origem,)):
        for braco, r in banco.respostas(l["id"]).items():
            f = r["final"]
            linhas.append({"caso": f"{l['ativo'][:3]} {l['momento'][5:16]}", "braco": braco, "contexto": f["contexto"], "direcao_1h": f["direcao_1h"], "conf": f["confianca"],
                           "decisao": f["decisao"], "plano": f["plano"]["id"] if f["plano"] else "", "h": f["horizonte"] or "", "espera": f["motivo_espera"],
                           "erro_1": f.get("primeiro_erro", ""), "erros": "; ".join(f.get("erros", [])), "corr": r.get("correcoes", 0), "tokens": r.get("tokens", 0),
                           "s": r.get("segundos", 0), "cortada": any(c["cortada"] for x in r.get("chamadas", {}).values() for c in x)})
    return pd.DataFrame(linhas)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("comando", choices=["ensaio", "ensaio2", "resumo", "vivo", "rodada"])
    p.add_argument("--uma", action="store_true")
    p.add_argument("--origem", default="ensaio2", choices=["ensaio", "ensaio2"], help="qual ensaio o resumo mostra")
    a = p.parse_args()
    banco = Banco()
    if a.comando == "ensaio":
        raise SystemExit("O primeiro ensaio terminou em 18/12/2026 e está guardado. O novo é `ensaio2`.")
    elif a.comando == "ensaio2":
        historico(banco, "ensaio2", casos_do_ensaio())
    elif a.comando == "rodada":
        conferir_congelamento()
        historico(banco, "rodada", casos_da_rodada())
    elif a.comando == "vivo":
        vivo(banco, a.uma)
    else:
        print(resumo(banco, a.origem).to_string())


if __name__ == "__main__":
    main()
