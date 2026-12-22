"""Registro próprio da terceira versão, em `dados/tese/debate_v3/`. Só acrescenta, como o original."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from debate import banco as original

from .sinais import Dossie3

PASTA = original.PASTA.parent / "debate_v3"
ORIGENS = ("ensaio3",)


class Banco(original.Banco):
    def __init__(self, caminho: Path | str = PASTA / "debate_v3.db", so_leitura: bool = False):
        super().__init__(caminho, so_leitura)

    def caso(self, chave: str, origem: str, d: Dossie3) -> None:
        if origem not in ORIGENS:
            raise ValueError(f"Origem desconhecida: {origem}")
        with self.con:
            self.con.execute("INSERT OR IGNORE INTO casos VALUES (?, ?, ?, ?, ?, ?)", (chave, origem, d.ativo, d.momento, original.agora().isoformat(), json.dumps(asdict(d), ensure_ascii=False)))

    def dossie(self, chave: str) -> Dossie3 | None:
        l = self.con.execute("SELECT dossie FROM casos WHERE id = ?", (chave,)).fetchone()
        return Dossie3(**json.loads(l["dossie"])) if l else None
