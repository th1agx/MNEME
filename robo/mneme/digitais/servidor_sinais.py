"""Servidor dos sinais do cenário escolhido para o card da extensão do Chrome (Motor 02). Tudo fica na VPS.

Escuta só dentro da VPS (o compose publica em 127.0.0.1:8787); a extensão chega por um túnel SSH a partir do Mac
(`colaborar/tunel-sinais.sh`). Nenhuma porta abre para a internet e nada passa pela Cloudflare.

- GET  /api/sinais          sinais dos últimos 30 minutos das estratégias de `dados/digitais/cenario.json`, com o resultado,
                            o último sinal e o placar do dia (desde a meia-noite de Brasília)
- GET  /api/historico       histórico do cenário por paridade, estratégia e hora de Brasília, separado entre teste demo
                            e recomendação paper; taxa, P&L médio e payout vêm do diário já apurado
- GET  /api/leitura         velas, linhas que o motor lê e a previsão (probabilidade e cone) para o gráfico
- POST /api/sinais/entrada  o que a pessoa fez: entrou ou não e o payout que a corretora mostrou (captura assistida)

Lê o diário do motor só para leitura. O "entrei" fica em `dados/digitais/entradas.db`. Nada aqui opera: quem clica na
corretora é sempre a pessoa. A chave de leitura vem do `.env` (`MNEME_SINAIS_LER`).

    python -m mneme.digitais.servidor_sinais
"""

from __future__ import annotations

import hmac
import json
import logging
import os
import sqlite3
import threading
from collections import Counter
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pandas as pd

from ..config import PASTA_DADOS
from ..dados.armazem import ArmazemVelas
from ..motor.ciclo import DIAS_DE_JANELA
from ..setups import SETUPS
from .leitura_grafico import leitura

log = logging.getLogger("mneme.sinais")
JANELA = timedelta(minutes=30)
BRASILIA = timezone(timedelta(hours=-3))  # o dia do placar vira à meia-noite de Brasília, como a meta e o limite do dia
CORRETORAS = {"quotex", "iqoption", "outra"}


def tempo_grafico(estrategia: str) -> str:
    """O timeframe faz parte da identidade do sinal e aparece no card da extensão."""
    partes = estrategia.split("|")
    return partes[2] if len(partes) == 4 and partes[2].endswith("m") else "?"


class ErroPedido(Exception):
    def __init__(self, status: int, mensagem: str):
        super().__init__(mensagem)
        self.status = status


class Servidor:
    def __init__(self, diario: Path, cenario: Path, entradas: Path, chave: str, relogio=lambda: datetime.now(timezone.utc),
                 mercado: Path | None = None, modelos: Path | None = None):
        self.diario, self.cenario, self.entradas, self.chave, self.relogio = Path(diario), Path(cenario), Path(entradas), chave, relogio
        self.mercado, self.modelos = (Path(mercado) if mercado else None), (Path(modelos) if modelos else None)
        self._cache_leitura: tuple[str, str, dict] | None = None
        self._trava = threading.Lock()
        self.entradas.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.entradas) as con:
            con.execute("CREATE TABLE IF NOT EXISTS entradas (sinal_id TEXT PRIMARY KEY, entrou INTEGER NOT NULL, payout REAL, corretora TEXT, registrado_em TEXT NOT NULL)")

    def autorizado(self, chave: str | None) -> bool:
        return len(self.chave) >= 24 and chave is not None and hmac.compare_digest(chave, self.chave)

    def _diario(self) -> sqlite3.Connection:
        con = sqlite3.connect(f"file:{self.diario}?mode=ro", uri=True, timeout=5)
        con.row_factory = sqlite3.Row
        return con

    def _sinais_forex_sombra(self, ativo: str | None = None, limite: int = 10) -> list[dict]:
        """Últimos sinais da carteira sombra atual, separados das recomendações oficiais."""
        agora = self.relogio()
        if agora.tzinfo is None:
            agora = agora.replace(tzinfo=timezone.utc)
        desde = (agora - timedelta(hours=24)).isoformat()
        paridade = "".join(c for c in str(ativo or "").upper() if c.isalpha())
        try:
            con = self._diario()
            try:
                sql = """SELECT chave, ativo, timeframe, direcao, entrada_em, expira_em, situacao,
                         resultado, pnl, encerrado_em FROM sinais_forex_sombra
                         WHERE carteira = 'sombra_atual' AND entrada_em >= ?"""
                parametros: list[object] = [desde]
                if paridade:
                    sql += " AND ativo = ?"
                    parametros.append(paridade)
                sql += " ORDER BY entrada_em DESC LIMIT ?"
                parametros.append(max(1, min(int(limite), 50)))
                linhas = con.execute(sql, parametros).fetchall()
            finally:
                con.close()
        except sqlite3.OperationalError:
            # O motor pode ainda não ter criado a tabela na primeira inicialização.
            return []

        saida = []
        for linha in linhas:
            entrada = pd.Timestamp(linha["entrada_em"])
            expira = pd.Timestamp(linha["expira_em"])
            saida.append({
                "id": f"forex-sombra|{linha['chave']}",
                "ativo": linha["ativo"],
                "tempo_grafico": f"M{linha['timeframe']}",
                "direcao": "COMPRA" if int(linha["direcao"]) > 0 else "VENDA",
                "entrada_em": entrada.isoformat(),
                "expira_em": expira.isoformat(),
                "expiracao_min": max(1, int((expira - entrada).total_seconds() / 60)),
                "situacao": linha["situacao"],
                "resultado": linha["resultado"],
                "pnl_simulado": linha["pnl"],
                "encerrado_em": linha["encerrado_em"],
            })
        return saida

    def pares(self) -> dict:
        """Paridades do cenário e dos registros Forex recentes exibidos no HUD."""
        estrategias = json.loads(self.cenario.read_text(encoding="utf-8")).get("estrategias", [])
        pares = []
        for estrategia in estrategias:
            partes = estrategia.split("|")
            if len(partes) == 4 and partes[0].isalpha():
                par = {"ativo": partes[0], "tempo_grafico": tempo_grafico(estrategia)}
                if par not in pares:
                    pares.append(par)
        try:
            con = self._diario()
            try:
                forex = con.execute("SELECT DISTINCT ativo FROM sinais_forex_sombra WHERE carteira = 'sombra_atual' ORDER BY ativo").fetchall()
            finally:
                con.close()
            for linha in forex:
                par = {"ativo": str(linha["ativo"]), "tempo_grafico": "5m"}
                if par not in pares:
                    pares.append(par)
        except sqlite3.OperationalError:
            pass
        return {"pares": pares}

    def _estudos(self, cenario: dict, ativo: str, agora: datetime) -> list[dict]:
        """Lê hipóteses configuradas para o HUD sem registrá-las como recomendação.

        Estudos são calculados apenas sobre velas já recebidas. Eles ficam numa
        coleção própria na resposta porque ainda não passaram pelo Motor/Risk
        Engine e, portanto, não podem virar sinal oficial nem aceitar entrada.
        """
        if not self.mercado:
            return []
        configurados = cenario.get("estudos", [])
        if not isinstance(configurados, list):
            return []
        armazem = ArmazemVelas(self.mercado)
        saida: list[dict] = []
        for estudo in configurados:
            if not isinstance(estudo, dict):
                continue
            nome, par = str(estudo.get("nome", "")), "".join(c for c in str(estudo.get("ativo", "")).upper() if c.isalpha())
            if ativo and par != ativo:
                continue
            setup = SETUPS.get(nome)
            try:
                expiracao, dias = int(estudo.get("expiracao_min")), int(estudo.get("janela_dias"))
            except (TypeError, ValueError):
                continue
            if not setup or not par or expiracao <= 0 or dias <= 0:
                continue
            velas = armazem.ler(par, inicio=(pd.Timestamp(agora) - pd.Timedelta(days=dias)).to_pydatetime(), como_de=agora)
            if velas.empty:
                continue
            sinal = setup(velas)
            for quando, direcao in sinal[sinal != 0].items():
                entrada = pd.Timestamp(quando) + pd.Timedelta(minutes=1)
                vence = entrada + pd.Timedelta(minutes=expiracao)
                if entrada > pd.Timestamp(agora) or vence < pd.Timestamp(agora):
                    continue
                direcao = "CALL" if int(direcao) > 0 else "PUT"
                saida.append({"id": f"estudo|{nome}|{par}|{pd.Timestamp(quando).isoformat()}", "nome": nome, "ativo": par,
                              "tempo_grafico": str(estudo.get("tempo_grafico", "15m")), "direcao": direcao,
                              "expiracao_min": expiracao, "entrada_em": entrada.isoformat(), "decidido_em": pd.Timestamp(quando).isoformat(),
                              "resultado": None, "aviso": "Estudo em validação — não operar."})
        return sorted(saida, key=lambda item: item["entrada_em"], reverse=True)

    @staticmethod
    def _estudos_monitorados(cenario: dict, ativo: str) -> list[dict]:
        """Metadados para o HUD informar que a pesquisa segue ativa sem sinal."""
        configurados = cenario.get("estudos", [])
        if not isinstance(configurados, list):
            return []
        saida = []
        for estudo in configurados:
            if not isinstance(estudo, dict):
                continue
            nome = str(estudo.get("nome", ""))
            par = "".join(c for c in str(estudo.get("ativo", "")).upper() if c.isalpha())
            if not nome or not par or (ativo and par != ativo):
                continue
            item = {"nome": nome, "ativo": par, "tempo_grafico": str(estudo.get("tempo_grafico", "15m"))}
            if item not in saida:
                saida.append(item)
        return saida

    def sinais(self, ativo: str | None = None) -> dict:
        agora = self.relogio()
        cenario = json.loads(self.cenario.read_text(encoding="utf-8"))
        estrategias = list(cenario.get("estrategias", []))
        paridade = "".join(c for c in str(ativo or "").upper() if c.isalpha())
        if paridade:
            estrategias = [e for e in estrategias if e.split("|")[0] == paridade]
        saida, testes = [], []
        dia = {"aprovadas": {"sinais": 0, "ganhos": 0, "perdas": 0, "abertos": 0},
               "testes": {"sinais": 0, "ganhos": 0, "perdas": 0, "abertos": 0}}
        ultimo, bloqueios = None, Counter()
        if estrategias:
            con = self._diario()
            try:
                marcas = ",".join("?" * len(estrategias))
                linhas = con.execute(f"SELECT chave, estrategia, ativo, decidido_em, sinal, situacao, resultado, tipo, motivos_recusa FROM decisoes "
                                     f"WHERE estrategia IN ({marcas}) ORDER BY decidido_em DESC LIMIT 100", estrategias).fetchall()
            finally:
                con.close()
            limite = agora - JANELA
            inicio_dia = agora.astimezone(BRASILIA).replace(hour=0, minute=0, second=0, microsecond=0)
            for l in linhas:
                s = json.loads(l["sinal"])
                if s.get("acao") not in ("CALL", "PUT"):
                    continue
                item = {"id": l["chave"], "ativo": l["ativo"], "tempo_grafico": tempo_grafico(l["estrategia"]), "direcao": s["acao"], "expiracao_min": int(s["expiracao_min"]),
                        "entrada_em": s["entrada_em"], "decidido_em": l["decidido_em"], "estrategia": l["estrategia"],
                        "cenario": str(cenario.get("cenario", ""))[:120], "preco_referencia": s.get("preco_referencia"),
                        "resultado": l["resultado"] if l["situacao"] == "encerrada" else None}
                entrada = datetime.fromisoformat(s["entrada_em"])
                grupo = "testes" if l["tipo"] == "sombra" else "aprovadas"
                if entrada >= inicio_dia:
                    placar = dia[grupo]
                    placar["sinais"] += 1
                    chave = {"ganho": "ganhos", "perda": "perdas"}.get(item["resultado"] or "", "abertos" if item["resultado"] is None else None)
                    if chave:
                        placar[chave] += 1
                if l["tipo"] == "sombra":
                    if entrada >= limite:
                        testes.append(item)
                        bloqueios.update(str(motivo) for motivo in json.loads(l["motivos_recusa"]) if str(motivo).strip())
                    continue  # hipótese em estudo: não é recomendação nem entra no placar
                ultimo = ultimo or item  # as linhas vêm da mais nova para a mais velha
                if entrada >= limite:
                    saida.append(item)
        return {"agora": agora.isoformat(), "sinais": saida, "testes": testes, "dia": dia, "ultimo": ultimo,
                "bloqueios": [{"motivo": motivo, "ocorrencias": ocorrencias} for motivo, ocorrencias in sorted(bloqueios.items(), key=lambda item: (-item[1], item[0]))[:3]],
                "estudos": self._estudos(cenario, paridade, agora), "estudos_monitorados": self._estudos_monitorados(cenario, paridade),
                "forex_sombra": self._sinais_forex_sombra(paridade)}

    def historico(self, ativo: str | None = None) -> dict:
        """Mede o diário completo do cenário sem promover hipótese a recomendação.

        A taxa ignora empates e a expectativa é a média do P&L já apurado.
        A hora é a da entrada em Brasília, para permitir comparar janelas iguais
        para a pessoa que acompanha a corretora.
        """
        estrategias = list(json.loads(self.cenario.read_text(encoding="utf-8")).get("estrategias", []))
        paridade = "".join(c for c in str(ativo or "").upper() if c.isalpha())
        if paridade:
            estrategias = [e for e in estrategias if e.split("|")[0] == paridade]
        grupos: dict[tuple[str, str, int, str], list[sqlite3.Row]] = {}
        if estrategias:
            con = self._diario()
            try:
                marcas = ",".join("?" * len(estrategias))
                linhas = con.execute(f"SELECT estrategia, ativo, sinal, tipo, situacao, resultado, pnl, tamanho FROM decisoes "
                                    f"WHERE estrategia IN ({marcas})", estrategias).fetchall()
            finally:
                con.close()
            for linha in linhas:
                sinal = json.loads(linha["sinal"])
                entrada = pd.Timestamp(sinal.get("entrada_em"))
                if entrada.tzinfo is None:
                    entrada = entrada.tz_localize("UTC")
                hora = int(entrada.tz_convert(BRASILIA).hour)
                categoria = "testes_demo" if linha["tipo"] == "sombra" else "recomendacoes_paper"
                grupos.setdefault((linha["ativo"], linha["estrategia"], hora, categoria), []).append(linha)

        def medir(linhas: list[sqlite3.Row]) -> dict:
            ganhos = sum(l["resultado"] == "ganho" for l in linhas)
            perdas = sum(l["resultado"] == "perda" for l in linhas)
            empates = sum(l["resultado"] == "empate" for l in linhas)
            fechadas = [l for l in linhas if l["situacao"] == "encerrada"]
            p = ganhos + perdas
            retornos = [float(l["pnl"]) / float(l["tamanho"]) for l in fechadas if l["pnl"] is not None and float(l["tamanho"]) > 0]
            expectativa = round(sum(retornos) / len(retornos), 6) if retornos else None
            return {"sinais": len(linhas), "ganhos": ganhos, "perdas": perdas, "empates": empates,
                    "abertos": sum(l["situacao"] == "aberta" for l in linhas), "sem_preco": sum(l["situacao"] == "sem_preco" for l in linhas),
                    "acerto": ganhos / p if p else None, "expectativa": expectativa}

        saida = []
        for (par, estrategia, hora, categoria), linhas in grupos.items():
            medida = medir(linhas)
            payouts = [float(json.loads(l["sinal"]).get("payout")) for l in linhas if isinstance(json.loads(l["sinal"]).get("payout"), (int, float))]
            payout_medio = sum(payouts) / len(payouts) if payouts else None
            saida.append({"ativo": par, "estrategia": estrategia, "hora_brasilia": hora, "categoria": categoria, **medida,
                          "payout_medio": payout_medio, "ponto_equilibrio": 1 / (1 + payout_medio) if payout_medio else None})
        ordem = {"recomendacoes_paper": 0, "testes_demo": 1}
        saida.sort(key=lambda item: (ordem[item["categoria"]], item["ativo"], item["estrategia"], item["hora_brasilia"]))
        resumo = {}
        for categoria in ("testes_demo", "recomendacoes_paper"):
            todas = [linha for linhas in grupos.values() for linha in linhas if ("testes_demo" if linha["tipo"] == "sombra" else "recomendacoes_paper") == categoria]
            resumo[categoria] = medir(todas)
        return {"grupos": saida, "resumo": resumo}

    def leitura(self, ativo: str | None = None) -> dict:
        """Velas, linhas e previsão da paridade pedida, recalculadas no máximo uma vez por minuto."""
        if not self.mercado or not self.modelos:
            raise ErroPedido(503, "leitura do gráfico não configurada")
        agora = pd.Timestamp(self.relogio())
        minuto = agora.floor("min").isoformat()
        with self._trava:
            estrategias = json.loads(self.cenario.read_text(encoding="utf-8")).get("estrategias", [])
            if not estrategias:
                raise ErroPedido(404, "nenhuma estratégia no cenário")
            paridade = "".join(c for c in str(ativo or "").upper() if c.isalpha())
            estrategia = next((e for e in estrategias if not paridade or e.split("|")[0] == paridade), None)
            if estrategia is None:
                raise ErroPedido(404, "paridade não configurada no cenário")
            if self._cache_leitura and self._cache_leitura[:2] == (minuto, estrategia):
                return self._cache_leitura[2]
            ativo, _, candle, expiracao = estrategia.split("|")
            candle, expiracao = int(candle.rstrip("m")), int(expiracao.rstrip("m"))
            modelo = json.loads((self.modelos / f"{estrategia.replace('|', '_')}.json").read_text(encoding="utf-8"))
            dias = DIAS_DE_JANELA.get(candle, 30)  # a mesma janela do motor: a probabilidade bate com a dele
            v = ArmazemVelas(self.mercado).ler(ativo, inicio=(agora - pd.Timedelta(days=dias)).to_pydatetime(), como_de=agora.to_pydatetime())
            if v.empty:
                raise ErroPedido(404, f"sem velas de {ativo}")
            r = {"ativo": ativo, "estrategia": estrategia, **leitura(v, candle, expiracao, modelo, agora)}
            self._cache_leitura = (minuto, estrategia, r)
            return r

    def registrar_entrada(self, corpo: dict) -> None:
        sinal_id, entrou, payout = corpo.get("sinal_id"), corpo.get("entrou"), corpo.get("payout")
        if not isinstance(sinal_id, str) or not 0 < len(sinal_id) <= 120 or not isinstance(entrou, bool):
            raise ErroPedido(400, "entrada inválida")
        if payout is not None and not (isinstance(payout, (int, float)) and 0 < payout <= 1):
            raise ErroPedido(400, "o payout é uma fração (0,87 para 87%)")
        con = self._diario()
        try:
            if con.execute("SELECT 1 FROM decisoes WHERE chave = ?", (sinal_id,)).fetchone() is None:
                raise ErroPedido(404, "sinal desconhecido")
        finally:
            con.close()
        corretora = corpo.get("corretora") if corpo.get("corretora") in CORRETORAS else "outra"
        with sqlite3.connect(self.entradas) as con:
            con.execute("INSERT OR REPLACE INTO entradas VALUES (?, ?, ?, ?, ?)",
                        (sinal_id, int(entrou), payout, corretora, self.relogio().isoformat()))


def criar_servidor(s: Servidor, endereco: str, porta: int) -> ThreadingHTTPServer:
    class Pedido(BaseHTTPRequestHandler):
        def _responder(self, status: int, corpo: dict) -> None:
            dados = json.dumps(corpo, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json; charset=utf-8")
            self.send_header("cache-control", "no-store")
            self.send_header("content-length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        def _tratar(self, metodo: str) -> None:
            try:
                if not s.autorizado(self.headers.get("x-mneme-chave")):
                    raise ErroPedido(401, "chave inválida")
                caminho = urlparse(self.path)
                if metodo == "GET" and caminho.path == "/api/sinais":
                    ativo = parse_qs(caminho.query).get("ativo", [None])[-1]
                    return self._responder(200, s.sinais(ativo))
                if metodo == "GET" and caminho.path == "/api/pares":
                    return self._responder(200, s.pares())
                if metodo == "GET" and caminho.path == "/api/historico":
                    ativo = parse_qs(caminho.query).get("ativo", [None])[-1]
                    return self._responder(200, s.historico(ativo))
                if metodo == "GET" and caminho.path == "/api/leitura":
                    ativo = parse_qs(caminho.query).get("ativo", [None])[-1]
                    return self._responder(200, s.leitura(ativo))
                if metodo == "POST" and self.path == "/api/sinais/entrada":
                    tamanho = min(int(self.headers.get("content-length") or 0), 4096)
                    try:
                        corpo = json.loads(self.rfile.read(tamanho) or b"{}")
                    except json.JSONDecodeError:
                        raise ErroPedido(400, "JSON inválido") from None
                    s.registrar_entrada(corpo if isinstance(corpo, dict) else {})
                    return self._responder(200, {"ok": True})
                raise ErroPedido(404, "caminho desconhecido")
            except ErroPedido as e:
                self._responder(e.status, {"erro": str(e)})
            except Exception:
                log.exception("pedido falhou")
                self._responder(500, {"erro": "falha interna"})

        def do_GET(self):  # noqa: N802 - nome exigido pelo http.server
            self._tratar("GET")

        def do_POST(self):  # noqa: N802
            self._tratar("POST")

        def log_message(self, *_):  # sem um log por pedido: a extensão consulta a cada 2 s
            pass

    return ThreadingHTTPServer((endereco, porta), Pedido)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    dados = Path(os.getenv("MNEME_DADOS", str(PASTA_DADOS)))
    chave = os.getenv("MNEME_SINAIS_LER", "")
    if len(chave) < 24:
        raise SystemExit("Defina MNEME_SINAIS_LER no .env (a mesma chave colada nas opções da extensão).")
    s = Servidor(dados / "operacao" / "diario.db", dados / "digitais" / "cenario.json", dados / "digitais" / "entradas.db", chave,
                 mercado=Path(os.getenv("MNEME_DADOS_MERCADO", str(dados / "mercado"))), modelos=dados / "modelos" / "motor")
    porta = int(os.getenv("MNEME_SINAIS_PORTA", "8787"))
    log.info("servidor de sinais na porta %s (só acessível dentro da VPS ou pelo túnel SSH)", porta)
    criar_servidor(s, "0.0.0.0", porta).serve_forever()  # dentro do contêiner; o compose publica só em 127.0.0.1


if __name__ == "__main__":
    main()
