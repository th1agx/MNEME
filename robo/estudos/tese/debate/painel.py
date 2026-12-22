"""Painel do D1: gráfico ao vivo do perpétuo da Binance, decisões, raciocínio e operações simuladas. Só leitura.

    uv run python estudos/tese/debate/painel.py              # http://127.0.0.1:8791
    uv run python estudos/tese/debate/painel.py --decidir    # liga também a análise ao vivo, a cada hora

O resultado só aparece na trilha ao vivo. Nos casos históricos fica oculto, e o gráfico para no instante da decisão.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import queue
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

RAIZ = Path(__file__).resolve().parents[3]
if __name__ == "__main__":
    sys.path[0] = str(RAIZ / "estudos" / "tese")
    sys.path.insert(1, str(RAIZ))

import pandas as pd  # noqa: E402
import websockets  # noqa: E402

from debate.banco import ORIGENS, PASTA, Banco, agora  # noqa: E402
from debate.dados import ATIVOS, DIAS, Binance, Dados, Historico  # noqa: E402
from debate.simular import simular  # noqa: E402
from debate.tecnicas import ler as ler_tecnicas  # noqa: E402
from mneme import indicadores as ind  # noqa: E402

PORTA = 8791
FLUXO = "wss://fstream.binance.com/market/stream?streams="
INTERVALOS = {"5min": "5m", "15min": "15m", "1h": "1h", "4h": "4h"}
TEMPOS = {v: k for k, v in INTERVALOS.items()}
VELAS = 500
ARQUIVOS = {"/": ("index.html", "text/html"), "/painel.css": ("painel.css", "text/css"), "/painel.js": ("painel.js", "text/javascript"),
            "/grafico.js": ("grafico.js", "text/javascript")}
LOGO = RAIZ.parent / "public" / "assets" / "brand" / "mneme-horizontal.png"


class Mercado:
    """Velas ao vivo em memória e avisos para as páginas abertas. Recarrega por REST a cada reconexão."""

    def __init__(self):
        self.velas: dict[tuple[str, str], list] = {}
        self.ouvintes: set[queue.Queue] = set()
        self.estado, self.atraso_ms = "conectando", None
        self.decidindo = lambda: False

    def avisar(self, tipo: str, dados) -> None:
        for q in list(self.ouvintes):
            try:
                q.put_nowait((tipo, dados))
            except queue.Full:  # página parada: ela se refaz ao reconectar
                self.ouvintes.discard(q)

    def mudar_estado(self, estado: str) -> None:
        if estado != self.estado:
            self.estado = estado
            self.avisar("conexao", {"estado": estado})

    def receber(self, mensagem: dict) -> None:
        d = mensagem.get("data") or {}
        if d.get("e") != "kline":
            return
        k = d["k"]
        vela = [k["t"], *(float(k[x]) for x in "ohlcv")]
        chave = (d["s"], TEMPOS[k["i"]])
        v = self.velas.setdefault(chave, [])
        if v and v[-1][0] == vela[0]:
            v[-1] = vela
        elif not v or vela[0] > v[-1][0]:
            v.append(vela)
            del v[:-VELAS]
        self.atraso_ms = max(0, int(time.time() * 1000) - d["E"])
        self.avisar("vela", {"ativo": chave[0], "tempo": chave[1], "vela": vela, "atraso_ms": self.atraso_ms})

    def carregar(self, binance: Binance) -> None:
        for a in ATIVOS:
            for tempo, intervalo in INTERVALOS.items():
                self.velas[(a, tempo)] = [[x[0], *(float(y) for y in x[1:6])] for x in binance.pedir("/fapi/v1/klines", symbol=a, interval=intervalo, limit=VELAS)]
        self.avisar("recarregar", {})

    async def acompanhar(self) -> None:
        binance = Binance()
        url = FLUXO + "/".join(f"{a.lower()}@kline_{i}" for a in ATIVOS for i in TEMPOS)
        while True:
            try:
                await asyncio.to_thread(self.carregar, binance)
                self.mudar_estado("só por consulta")
                async with websockets.connect(url, open_timeout=10) as ws:
                    while True:
                        self.receber(json.loads(await asyncio.wait_for(ws.recv(), 20)))
                        self.mudar_estado("tempo real")
            except Exception as erro:
                self.mudar_estado("sem conexão" if not self.velas else "reconectando")
                print(f"{agora():%H:%M:%S} fluxo: {type(erro).__name__}", flush=True)
                await asyncio.sleep(5)


class Contas:
    """Operações simuladas da trilha ao vivo. As encerradas não mudam mais e ficam guardadas."""

    def __init__(self, fonte):
        self.fonte, self.prontas, self.abertas = fonte, {}, {}
        self.trava = threading.Lock()
        self.lidas: dict[str, tuple] = {}

    def _dados(self, ativo: str, inicio: pd.Timestamp) -> tuple:
        minuto = agora().floor("1min")
        lida = self.lidas.get(ativo)
        if lida is None or lida[0] != minuto or lida[1] > inicio:
            de = inicio.floor("1min")
            self.lidas[ativo] = lida = (minuto, de, self.fonte.velas(ativo, de, agora()), self.fonte.funding(ativo))
        return lida[2], lida[3]

    def operacao(self, chave: str, ativo: str, final: dict, pronta: pd.Timestamp) -> dict | None:
        if not final.get("plano"):
            return None
        with self.trava:
            if chave in self.prontas:
                return self.prontas[chave]
            try:
                velas, funding = self._dados(ativo, pronta)
                o = simular(final["plano"], velas, pronta, ativo, final["horizonte"], funding)
            except Exception as erro:  # sem rede: mostra a última conta e diz que está velha
                return (self.abertas.get(chave) or {"estado": "sem preço", "r": 0.0}) | {"falha": type(erro).__name__}
            o["calculada_em"] = agora().isoformat()
            if o["estado"] in ("encerrada", "não entrou"):
                self.prontas[chave] = o
            self.abertas[chave] = o
            return o


def listar(banco: Banco, origem: str, contas: Contas, limite: int = 200) -> list[dict]:
    """Um item por caso. A operação simulada só é calculada na trilha ao vivo."""
    itens = []
    for l in banco.con.execute("SELECT id, ativo, momento FROM casos WHERE origem = ? ORDER BY momento DESC, ativo LIMIT ?", (origem, limite)).fetchall():
        rs = banco.respostas(l["id"])
        r = rs.get("debate")
        f = (r or {}).get("final") or {}
        operacao = contas.operacao(l["id"], l["ativo"], f, pd.Timestamp(r["pronta_em"])) if r and origem == "vivo" else None
        itens.append({"id": l["id"], "origem": origem, "simulada": True, "ativo": l["ativo"], "momento": l["momento"], "pronta_em": (r or {}).get("pronta_em"),
                      "decisao": f.get("decisao"), "direcao": f.get("direcao_1h"), "confianca": f.get("confianca"), "plano": f.get("plano"), "horizonte": f.get("horizonte"),
                      "motivo_espera": f.get("motivo_espera"), "operacao": operacao,
                      "outros": {b: rs[b]["final"]["decisao"] for b in ("unico", "regra") if b in rs}})
    return itens


def somar(casos: list[dict]) -> dict:
    ops = [c["operacao"] for c in casos if c["operacao"]]
    fechadas, abertas = ([o for o in ops if o["estado"] == e] for e in ("encerrada", "aberta"))
    return {"abertas": len(abertas), "encerradas": len(fechadas), "r_encerradas": sum(o["r"] for o in fechadas), "r_abertas": sum(o["r"] for o in abertas),
            "custo_r": sum((o["custo"] + o["funding"]) / o["risco"] for o in fechadas), "ganhos": sum(o["r"] > 0 for o in fechadas)}


CAMINHO_V3 = PASTA.parent / "debate_v3" / "debate_v3.db"


def abrir(caminho: Path, origem: str) -> Banco:
    """O terceiro ensaio tem registro próprio. Enquanto ele não existe, a trilha aparece vazia."""
    if origem != "ensaio3" or not Path(CAMINHO_V3).exists():
        return Banco(caminho, so_leitura=True)
    from debate_v3.banco import Banco as Banco3

    return Banco3(CAMINHO_V3, so_leitura=True)


def detalhar(banco: Banco, chave: str) -> dict | None:
    d = banco.dossie(chave)
    if d is None:
        return None
    r = banco.respostas(chave)
    debate = r.get("debate") or {}
    juiz = (debate.get("chamadas") or {}).get("juiz") or []
    return {"id": chave, "origem": chave.split("|")[0], "ativo": d.ativo, "momento": d.momento, "preco": d.preco, "evidencias": d.evidencias, "direcoes": d.direcoes,
            "sinais": getattr(d, "sinais", []), "condicoes": getattr(d, "condicoes", []), "deteccoes": d.deteccoes, "glossario": d.glossario, "versao": d.versao, "niveis": d.niveis, "planos": d.planos, "fontes": d.fontes, "dossie": d.texto, "bull": debate.get("bull"), "bear": debate.get("bear"),
            "final": debate.get("final"), "raciocinio": juiz[0]["raciocinio"] if juiz else "", "pronta_em": debate.get("pronta_em"), "segundos": debate.get("segundos"),
            "unico": (r.get("unico") or {}).get("final"), "regra": (r.get("regra") or {}).get("final")}


class Tecnicas:
    """Técnicas ao vivo, refeitas quando fecha uma vela de 5 minutos. A primeira leitura baixa 40 dias de velas de 1 minuto."""

    def __init__(self, fonte):
        self.fonte, self.trava, self.prontas = fonte, threading.Lock(), {}

    def ler(self, ativo: str, tempo: str) -> dict:
        marca = agora().floor("5min")
        with self.trava:
            guardada = self.prontas.get((ativo, tempo))
            if not guardada or guardada[0] != marca:
                velas = self.fonte.velas(ativo, marca - pd.Timedelta(days=DIAS), agora())
                guardada = self.prontas[(ativo, tempo)] = (marca, ler_tecnicas(ativo, tempo, velas[velas.index < marca]))
            return guardada[1]


def passos(banco: Banco) -> list[dict]:
    """As etapas do caso mais recente, em ordem."""
    u = ultima_etapa(banco)
    return [dict(l) for l in banco.con.execute("SELECT quando, caso, etapa, texto FROM etapas WHERE caso = ? ORDER BY id", (u["caso"],))] if u else []


def ultima_etapa(banco: Banco) -> dict | None:
    l = banco.con.execute("SELECT quando, caso, etapa, texto FROM etapas ORDER BY id DESC LIMIT 1").fetchone()
    return dict(l) if l else None


def limpar(x):
    """JSON não aceita NaN nem infinito."""
    if isinstance(x, dict):
        return {k: limpar(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [limpar(v) for v in x]
    return None if isinstance(x, float) and not math.isfinite(x) else x


def velas_do_passado(historico: Historico, ativo: str, momento: pd.Timestamp, tempo: str, dias: int = 40) -> list:
    """Velas fechadas até o instante da decisão. Nada depois dele sai daqui."""
    m = ind.reamostrar(historico.velas(ativo, momento - pd.Timedelta(days=dias if tempo == "4h" else 12 if tempo == "1h" else 5), momento), tempo).iloc[-VELAS:]
    return [[int(i.timestamp() * 1000), x.abertura, x.maxima, x.minima, x.fechamento, x.volume] for i, x in zip(m.index, m.itertuples())]


def servidor(porta: int, caminho: Path, mercado: Mercado, contas: Contas, tecnicas: Tecnicas | None = None) -> ThreadingHTTPServer:
    historico, trava = Historico(), threading.Lock()

    class Pedido(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _enviar(self, codigo: int, corpo: bytes, tipo: str = "application/json") -> None:
            self.send_response(codigo)
            self.send_header("Content-Type", f"{tipo}; charset=utf-8" if tipo != "image/png" else tipo)
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(corpo)

        def _json(self, dados, codigo: int = 200) -> None:
            self._enviar(codigo, json.dumps(limpar(dados), ensure_ascii=False).encode())

        def _recusar(self) -> None:
            self._json({"erro": "O painel só lê."}, 405)

        do_POST = do_PUT = do_DELETE = do_PATCH = _recusar

        def do_GET(self) -> None:
            if (self.headers.get("Host") or "").split(":")[0] not in ("127.0.0.1", "localhost"):
                return self._json({"erro": "Só atende esta máquina."}, 403)
            u = urlsplit(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            try:
                if u.path in ARQUIVOS:
                    nome, tipo = ARQUIVOS[u.path]
                    return self._enviar(200, (Path(__file__).parent / "painel" / nome).read_bytes(), tipo)
                if u.path == "/logo.png":
                    return self._enviar(200, LOGO.read_bytes(), "image/png")
                if u.path == "/api/fluxo":
                    return self._fluxo()
                if u.path not in ("/api/estado", "/api/caso", "/api/velas", "/api/tecnicas"):
                    return self._json({"erro": "Não encontrado."}, 404)
                banco = abrir(caminho, q.get("origem") or (q.get("id") or q.get("caso") or "").split("|")[0])
                try:
                    self._api(u.path, q, banco)
                finally:
                    banco.con.close()
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as erro:
                print(f"{agora():%H:%M:%S} {u.path}: {type(erro).__name__}: {erro}", flush=True)
                self._json({"erro": f"Falha ao ler: {type(erro).__name__}"}, 500)

        def _api(self, rota: str, q: dict, banco: Banco) -> None:
            if rota == "/api/estado":
                origem = q.get("origem", "vivo")
                if origem not in (*ORIGENS, "ensaio3"):
                    return self._json({"erro": "Origem desconhecida."}, 400)
                casos = listar(banco, origem, contas)
                return self._json({"origem": origem, "casos": casos, "resumo": somar(casos), "etapa": ultima_etapa(banco), "passos": passos(banco), "conexao": mercado.estado,
                                   "atraso_ms": mercado.atraso_ms, "agora": agora().isoformat(), "decidindo": mercado.decidindo()})
            if rota == "/api/caso":
                caso = detalhar(banco, q.get("id", ""))
                return self._json(caso or {"erro": "Caso não encontrado."}, 200 if caso else 404)
            ativo, tempo = q.get("ativo"), q.get("tempo")
            if ativo not in ATIVOS or tempo not in INTERVALOS:
                return self._json({"erro": "Ativo ou tempo desconhecido."}, 400)
            if "caso" not in q and rota == "/api/tecnicas":
                return self._json(tecnicas.ler(ativo, tempo))
            if "caso" not in q:
                return self._json({"velas": mercado.velas.get((ativo, tempo), []), "ate": None})
            d = banco.dossie(q["caso"])
            if d is None:
                return self._json({"erro": "Caso não encontrado."}, 404)
            with trava:
                if rota == "/api/tecnicas":
                    return self._json(ler_tecnicas(d.ativo, tempo, historico.janela(d.ativo, pd.Timestamp(d.momento)).velas, d.versao))
                return self._json({"velas": velas_do_passado(historico, d.ativo, pd.Timestamp(d.momento), tempo), "ate": d.momento})

        def _fluxo(self) -> None:
            fila: queue.Queue = queue.Queue(maxsize=500)
            mercado.ouvintes.add(fila)
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self._evento("conexao", {"estado": mercado.estado})
                while fila in mercado.ouvintes:
                    try:
                        self._evento(*fila.get(timeout=10))
                    except queue.Empty:
                        self._evento("vivo", {})
            except (BrokenPipeError, ConnectionResetError, TimeoutError):
                pass
            finally:
                mercado.ouvintes.discard(fila)

        def _evento(self, tipo: str, dados) -> None:
            self.wfile.write(f"event: {tipo}\ndata: {json.dumps(limpar(dados), ensure_ascii=False)}\n\n".encode())
            self.wfile.flush()

    ThreadingHTTPServer.daemon_threads = True
    return ThreadingHTTPServer(("127.0.0.1", porta), Pedido)


def vigiar(caminho: Path, mercado: Mercado) -> None:
    """Avisa a página quando surge etapa ou resposta nova, e a cada minuto para refazer as contas."""
    visto, pensado, arquivo = None, 0, caminho.with_name("pensando.json")
    while True:
        try:
            if arquivo.exists() and arquivo.stat().st_mtime_ns != pensado:
                pensado = arquivo.stat().st_mtime_ns
                if time.time() - pensado / 1e9 < 60:
                    mercado.avisar("pensando", json.loads(arquivo.read_text()))
        except (OSError, ValueError):  # pego no meio da troca: a próxima volta lê de novo
            pass
        try:
            lidos = []
            for origem in ("vivo", "ensaio3"):
                b = abrir(caminho, origem)
                lidos.append((ultima_etapa(b), b.con.execute("SELECT count(*) FROM respostas").fetchone()[0]))
                b.con.close()
            e, n = max((x[0] for x in lidos if x[0]), key=lambda x: x["quando"], default=None), tuple(x[1] for x in lidos)
            marca = (e and e["quando"], n, int(time.time() // 60))
            if marca != visto:
                visto = marca
                mercado.avisar("mudou", {"etapa": e})
        except Exception as erro:
            print(f"{agora():%H:%M:%S} registro: {type(erro).__name__}", flush=True)
        time.sleep(1)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--porta", type=int, default=PORTA)
    p.add_argument("--decidir", action="store_true", help="liga a análise ao vivo, a cada hora")
    p.add_argument("--banco", type=Path, default=PASTA / "debate.db", help="outro registro, só para testar a tela")
    a = p.parse_args()
    caminho = a.banco
    Banco(caminho).con.close()
    mercado, tecnicas = Mercado(), Tecnicas(Binance())
    s = servidor(a.porta, caminho, mercado, Contas(Binance()), tecnicas)
    threading.Thread(target=lambda: asyncio.run(mercado.acompanhar()), daemon=True).start()
    threading.Thread(target=vigiar, args=(caminho, mercado), daemon=True).start()
    filho = subprocess.Popen([sys.executable, str(Path(__file__).with_name("rodar.py")), "vivo"]) if a.decidir else None
    mercado.decidindo = lambda: filho is not None and filho.poll() is None
    print(f"Painel em http://127.0.0.1:{a.porta} (só leitura, simulado)", flush=True)
    signal.signal(signal.SIGTERM, signal.default_int_handler)  # ao parar o painel, para também a análise
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if filho:
            filho.terminate()


if __name__ == "__main__":
    main()
