"""Serviço da tese em sombra. Lê velas, eventos e o diário só para leitura; escreve só em `tese.db`, em `MNEME_TESE`.

    python -m mneme.quadro.tese_servico rodar          # uma tese por ativo a cada fechamento de 1 h
    python -m mneme.quadro.tese_servico uma            # só a última hora fechada, e apura o que der
    python -m mneme.quadro.tese_servico mostrar --ativo BTCUSDT
    python -m mneme.quadro.tese_servico resumo

Não tem caminho até ordem, motor, risco ou configuração.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sqlite3
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from ..analista import MODELO_PADRAO, URL_PADRAO, ClienteLLM
from ..config import PASTA_DADOS
from ..dados.armazem import ArmazemVelas, agora_utc
from ..dados.eventos import ArmazemEventos
from ..laboratorio.confluencia import grade_de_sinais
from . import tese as t
from .especialistas import CORTE, Contexto, carregar_manifestos, market_intel, order_flow, quant, technical
from .fontes import DiarioSoLeitura, LeitorEventos

log = logging.getLogger("mneme.tese")
ATIVOS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
DIAS_DE_HISTORICO = 60
MINIMO_DE_DIAS = 30
ESPECIALISTAS = (technical, quant, order_flow, market_intel)

ESQUEMA_SQL = """
CREATE TABLE IF NOT EXISTS teses (
    id TEXT PRIMARY KEY, ativo TEXT NOT NULL, momento TEXT NOT NULL, criada_em TEXT NOT NULL, versao TEXT NOT NULL, modelo TEXT NOT NULL,
    dossie TEXT NOT NULL, niveis TEXT NOT NULL, planos TEXT NOT NULL, resposta TEXT, aceita INTEGER NOT NULL, motivo TEXT NOT NULL,
    escolha TEXT NOT NULL, regra_h4 TEXT NOT NULL, aleatorio TEXT NOT NULL, segundos REAL NOT NULL, falhas TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS resultados (
    tese TEXT NOT NULL, quem TEXT NOT NULL, situacao TEXT NOT NULL, ret REAL NOT NULL, r REAL NOT NULL, detalhe TEXT NOT NULL,
    PRIMARY KEY (tese, quem)
);
"""
QUEM = {"llm": "escolha", "regra_h4": "regra_h4", "aleatorio": "aleatorio"}


class Teses:
    """Só de acréscimo: uma tese registrada não é reescrita."""

    def __init__(self, caminho: Path | str):
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(caminho, timeout=30)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.executescript(ESQUEMA_SQL)

    def conhecida(self, chave: str) -> bool:
        return self.con.execute("SELECT 1 FROM teses WHERE id = ?", (chave,)).fetchone() is not None

    def gravar(self, linha: dict) -> None:
        with self.con:
            self.con.execute(f"INSERT OR IGNORE INTO teses ({','.join(linha)}) VALUES ({','.join('?' * len(linha))})", tuple(linha.values()))


class Analista:
    def __init__(self, raiz_mercado: Path | str, teses: Teses, diario: Path | str, modelos: Path | str, cliente, relogio=agora_utc):
        self.raiz = Path(raiz_mercado)
        self.teses, self.caminho_diario, self.cliente, self.relogio = teses, Path(diario), cliente, relogio
        self.velas, self.eventos = ArmazemVelas(self.raiz), ArmazemEventos(self.raiz)
        self.pasta_modelos = Path(modelos)

    def _evidencias(self, ativo: str, momento: pd.Timestamp, velas: pd.DataFrame, agora: pd.Timestamp) -> tuple[list, list[str]]:
        """Os especialistas do quadro, sem estratégia configurada. A falha de um vira registro e não para os outros."""
        sinais = grade_de_sinais(velas, 60)
        vela = momento - pd.Timedelta(minutes=1)
        evidencias, falhas = [], []
        with DiarioSoLeitura(self.caminho_diario) as diario:
            ctx = Contexto(f"tese|{ativo}|{momento.isoformat()}", f"binance:spot:{ativo}", ativo, "cripto", 60, vela, momento,
                           sinais.loc[vela] if vela in sinais.index else pd.Series(dtype=float), (), {}, carregar_manifestos(self.pasta_modelos),
                           None, "tese", LeitorEventos(self.eventos), diario, False,
                           f"velas:{ativo}:1m@{velas.index[-1].isoformat()}", agora)
            for especialista in ESPECIALISTAS:
                try:
                    novas, _ = especialista(ctx)
                    for e in novas:
                        e.validar(momento)
                    evidencias += novas
                except Exception as erro:
                    falhas.append(f"{especialista.__name__}: {type(erro).__name__}"[:80])
        return evidencias, falhas

    def analisar(self, ativo: str, momento: pd.Timestamp) -> dict | None:
        """Uma tese para o fechamento de 1 h `momento`. None se já existe ou se falta histórico."""
        chave = f"{t.VERSAO}|{ativo}|{momento.isoformat()}"
        if self.teses.conhecida(chave):
            return None
        inicio = momento - pd.Timedelta(days=DIAS_DE_HISTORICO)
        v = self.velas.ler(ativo, inicio=inicio.to_pydatetime(), como_de=(momento + CORTE).to_pydatetime())
        v = v[v.index < momento]
        if v.empty or v.index[-1] < momento - pd.Timedelta(minutes=2) or v.index[-1] - v.index[0] < pd.Timedelta(days=MINIMO_DE_DIAS):
            return None
        relogio_ini = time.monotonic()
        agora = pd.Timestamp(self.relogio())
        evidencias, falhas = self._evidencias(ativo, momento, v, agora)
        leituras, niveis, atr_h1 = t.ler_tempos(v, ativo)
        preco = float(v["fechamento"].iloc[-1])
        planos = t.montar_planos(preco, atr_h1, niveis)
        dossie, ids = t.montar_dossie(ativo, momento, preco, atr_h1, leituras, t.evidencias_do_quadro(evidencias), niveis, planos)
        resposta, aceita, motivo = None, False, ""
        try:
            resposta = self.cliente.json(t.SISTEMA, f"<evidencias>\n{dossie}\n</evidencias>", t.esquema_resposta(ids, planos, niveis))
            aceita, motivo = t.verificar(resposta, ids, planos, niveis, dossie)
        except Exception as erro:  # LLM fora do ar não derruba o serviço nem as comparações
            motivo = f"llm indisponível: {type(erro).__name__}"
        segundos = time.monotonic() - relogio_ini
        linha = {"id": chave, "ativo": ativo, "momento": momento.isoformat(), "criada_em": pd.Timestamp(self.relogio()).isoformat(), "versao": t.VERSAO,
                 "modelo": getattr(self.cliente, "modelo", "?"), "dossie": dossie, "niveis": json.dumps(niveis, ensure_ascii=False),
                 "planos": json.dumps(planos), "resposta": None if resposta is None else json.dumps(resposta, ensure_ascii=False), "aceita": int(aceita),
                 "motivo": motivo, "escolha": resposta["plano"] if aceita else "aguardar", "regra_h4": t.escolha_regra(leituras["H4"]["tendencia"], planos),
                 "aleatorio": t.escolha_aleatoria(chave, planos), "segundos": round(segundos, 2), "falhas": json.dumps(falhas, ensure_ascii=False)}
        self.teses.gravar(linha)
        return linha

    def apurar(self) -> int:
        agora = pd.Timestamp(self.relogio())
        feitas = 0
        pendentes = self.teses.con.execute("SELECT * FROM teses WHERE (SELECT COUNT(*) FROM resultados r WHERE r.tese = teses.id) < ?", (len(QUEM),)).fetchall()
        for linha in pendentes:
            pronta = pd.Timestamp(linha["criada_em"])
            planos = {p["id"]: p for p in json.loads(linha["planos"])}
            niveis = {n["id"]: n["preco"] for n in json.loads(linha["niveis"])}
            fim = pronta + t.ESPERA_GATILHO + pd.Timedelta(minutes=t.PRAZO_MIN + 10)
            v = self.velas.ler(linha["ativo"], inicio=pronta.floor("min").to_pydatetime(), fim=fim.to_pydatetime(), como_de=agora.to_pydatetime())
            for quem, coluna in QUEM.items():
                if self.teses.con.execute("SELECT 1 FROM resultados WHERE tese = ? AND quem = ?", (linha["id"], quem)).fetchone():
                    continue
                plano = planos.get(linha[coluna])
                if plano is None:
                    res = {"situacao": "aguardou", "ret": 0.0, "r": 0.0}
                else:
                    inval = niveis.get(json.loads(linha["resposta"]).get("invalidacao")) if quem == "llm" else None
                    res = t.simular(plano, v, pronta, linha["ativo"], inval)
                if res is None:
                    continue
                with self.teses.con:
                    self.teses.con.execute("INSERT OR IGNORE INTO resultados VALUES (?, ?, ?, ?, ?, ?)",
                                           (linha["id"], quem, res["situacao"], res["ret"], res["r"], json.dumps(res)))
                feitas += 1
        return feitas


def resumo(teses: Teses, sorteios: int = 5000) -> dict:
    q = teses.con.execute
    total = q("SELECT COUNT(*), COALESCE(SUM(aceita), 0), COALESCE(AVG(segundos), 0) FROM teses WHERE versao = ?", (t.VERSAO,)).fetchone()
    tab = pd.read_sql("SELECT r.tese, substr(t.momento, 1, 10) dia, r.quem, r.situacao, r.r FROM resultados r JOIN teses t ON t.id = r.tese WHERE t.versao = ?",
                      teses.con, params=(t.VERSAO,))
    saida = {"teses": total[0], "aceitas": total[1], "segundos_medios": round(total[2], 1),
             "recusas": {m: n for m, n in q("SELECT motivo, COUNT(*) FROM teses WHERE versao = ? AND aceita = 0 GROUP BY motivo", (t.VERSAO,))}, "comparacoes": {}}
    if tab.empty:
        return saida
    operou = ~tab["situacao"].isin(["aguardou", "sem_gatilho", "passou_antes_de_entrar"])
    for quem, g in tab.groupby("quem"):
        ops = g[operou[g.index]]
        saida["comparacoes"][quem] = {"teses": int(len(g)), "operacoes": int(len(ops)), "r_total": float(g["r"].sum()),
                                      "r_por_tese": float(g["r"].mean()), "acerto": float((ops["r"] > 0).mean()) if len(ops) else None}
    largo = tab.pivot_table(index=["tese", "dia"], columns="quem", values="r")
    rng = np.random.default_rng(0)
    for quem in ("regra_h4", "aleatorio"):
        if {"llm", quem} <= set(largo.columns):
            dif = (largo["llm"] - largo[quem]).dropna().groupby(level="dia").agg(["sum", "count"])
            if len(dif) > 1:  # bootstrap de dias inteiros
                k = rng.integers(0, len(dif), size=(sorteios, len(dif)))
                medias = dif["sum"].to_numpy()[k].sum(1) / dif["count"].to_numpy()[k].sum(1)
                saida["comparacoes"][f"llm_menos_{quem}"] = {"dias": int(len(dif)), "r_por_tese": float(dif["sum"].sum() / dif["count"].sum()),
                                                            "ic95": [float(np.quantile(medias, 0.025)), float(np.quantile(medias, 0.975))]}
    saida["amostra_suficiente"] = bool(saida["comparacoes"].get("llm", {}).get("operacoes", 0) >= 200 and tab["dia"].nunique() >= 60)
    return saida


def mostrar(teses: Teses, ativo: str) -> str:
    l = teses.con.execute("SELECT * FROM teses WHERE ativo = ? ORDER BY momento DESC LIMIT 1", (ativo,)).fetchone()
    if l is None:
        return f"Sem tese registrada para {ativo}."
    situacao = "aceita na conferência" if l["aceita"] else f"recusada: {l['motivo']}"
    return "\n".join([l["dossie"], "", f"modelo: {l['modelo']} ({l['segundos']} s), {situacao}",
                      f"resposta: {l['resposta']}", f"decisão em sombra: {l['escolha']} | regra H4: {l['regra_h4']} | sorteio: {l['aleatorio']}"])


def montar(cliente=None) -> Analista:
    raiz = Path(os.getenv("MNEME_DADOS_MERCADO", str(PASTA_DADOS / "mercado")))
    dados = raiz.parent
    pasta = Path(os.getenv("MNEME_TESE", str(dados / "tese")))
    cliente = cliente or ClienteLLM(os.getenv("MNEME_LLM_MODELO", MODELO_PADRAO), URL_PADRAO, contexto=8192)
    return Analista(raiz, Teses(pasta / "tese.db"), os.getenv("MNEME_DIARIO", str(dados / "operacao" / "diario.db")),
                    os.getenv("MNEME_MODELOS", str(dados / "modelos")), cliente)


def ciclo(analista: Analista) -> dict:
    momento = pd.Timestamp(analista.relogio()).floor("1h")
    saida = {"novas": 0, "erros": 0}
    for ativo in ATIVOS:
        try:
            saida["novas"] += analista.analisar(ativo, momento) is not None
        except Exception:
            log.exception("Tese de %s falhou.", ativo)
            saida["erros"] += 1
    saida["apuradas"] = analista.apurar()
    return saida


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    p = argparse.ArgumentParser(prog="mneme.quadro.tese_servico")
    p.add_argument("comando", choices=["rodar", "uma", "mostrar", "resumo"])
    p.add_argument("--ativo", default="BTCUSDT", choices=ATIVOS)
    args = p.parse_args()
    analista = montar()
    if args.comando == "mostrar":
        print(mostrar(analista.teses, args.ativo))
    elif args.comando == "resumo":
        print(json.dumps(resumo(analista.teses), ensure_ascii=False, indent=1))
    elif args.comando == "uma":
        print(json.dumps(ciclo(analista), ensure_ascii=False))
    else:
        while True:  # o minuto 1 de cada hora dá tempo de a última vela chegar
            log.info(json.dumps(ciclo(analista), ensure_ascii=False))
            time.sleep(3600 - time.time() % 3600 + 60)


if __name__ == "__main__":
    main()
