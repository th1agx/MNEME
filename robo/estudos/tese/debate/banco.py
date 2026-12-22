"""Registro do D1 em SQLite próprio. Só acrescenta: caso e resposta gravados não são reescritos."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from .dossie import Dossie

PASTA = Path(__file__).resolve().parents[3] / "dados" / "tese" / "debate"
ORIGENS = ("ensaio", "ensaio2", "rodada", "vivo")
SQL = """
CREATE TABLE IF NOT EXISTS casos (id TEXT PRIMARY KEY, origem TEXT NOT NULL, ativo TEXT NOT NULL, momento TEXT NOT NULL, criado_em TEXT NOT NULL, dossie TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS respostas (caso TEXT NOT NULL, braco TEXT NOT NULL, pronta_em TEXT NOT NULL, dados TEXT NOT NULL, PRIMARY KEY (caso, braco));
CREATE TABLE IF NOT EXISTS etapas (id INTEGER PRIMARY KEY AUTOINCREMENT, quando TEXT NOT NULL, caso TEXT NOT NULL, etapa TEXT NOT NULL, texto TEXT NOT NULL);
"""


def agora() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC")


class Banco:
    def __init__(self, caminho: Path | str = PASTA / "debate.db", so_leitura: bool = False):
        caminho = Path(caminho)
        if so_leitura:
            self.con = sqlite3.connect(f"file:{caminho}?mode=ro", uri=True, timeout=10, check_same_thread=False)
        else:
            caminho.parent.mkdir(parents=True, exist_ok=True)
            self.con = sqlite3.connect(caminho, timeout=30)
            self.con.execute("PRAGMA journal_mode=WAL")
            self.con.executescript(SQL)
        self.con.row_factory = sqlite3.Row

    def caso(self, chave: str, origem: str, d: Dossie) -> None:
        if origem not in ORIGENS:
            raise ValueError(f"Origem desconhecida: {origem}")
        with self.con:
            self.con.execute("INSERT OR IGNORE INTO casos VALUES (?, ?, ?, ?, ?, ?)",
                             (chave, origem, d.ativo, d.momento, agora().isoformat(), json.dumps(asdict(d), ensure_ascii=False)))

    def resposta(self, chave: str, braco: str, dados: dict, pronta: pd.Timestamp) -> None:
        with self.con:
            self.con.execute("INSERT OR IGNORE INTO respostas VALUES (?, ?, ?, ?)", (chave, braco, pronta.isoformat(), json.dumps(dados, ensure_ascii=False)))

    def etapa(self, chave: str, etapa: str, texto: str = "") -> None:
        with self.con:
            self.con.execute("INSERT INTO etapas (quando, caso, etapa, texto) VALUES (?, ?, ?, ?)", (agora().isoformat(), chave, etapa, texto))

    def respostas(self, chave: str) -> dict[str, dict]:
        return {l["braco"]: json.loads(l["dados"]) | {"pronta_em": l["pronta_em"]} for l in self.con.execute("SELECT * FROM respostas WHERE caso = ?", (chave,))}

    def dossie(self, chave: str) -> Dossie | None:
        l = self.con.execute("SELECT dossie FROM casos WHERE id = ?", (chave,)).fetchone()
        return Dossie(**json.loads(l["dossie"])) if l else None
