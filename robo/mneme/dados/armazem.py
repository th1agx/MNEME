"""Velas em arquivos Parquet, um por par e por dia. Regravar um dia é barato e a troca do arquivo é atômica."""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from .velas import COLUNAS, com_lado, tabela, validar


class ArmazemVelas:
    def __init__(self, raiz: Path | str, intervalo_min: int = 1):
        self.raiz = Path(raiz)
        if intervalo_min <= 0:
            raise ValueError("O intervalo da vela deve ser positivo")
        self.intervalo_min = intervalo_min
        self.diretorio = f"velas_{intervalo_min // 60}h" if intervalo_min % 60 == 0 else f"velas_{intervalo_min}m"
        self.duracao = pd.Timedelta(minutes=intervalo_min)

    def _arquivo(self, par: str, dia: str) -> Path:
        return self.raiz / self.diretorio / par / f"{dia}.parquet"

    def _dias(self, par: str) -> list[Path]:
        return sorted((self.raiz / self.diretorio / par).glob("*.parquet"))

    def gravar(self, par: str, velas: pd.DataFrame, agora: datetime) -> int:
        """Valida e grava. A primeira versão de cada vela fica: a hora de chegada original não é reescrita."""
        if velas.empty:
            return 0
        boas, ruins = validar(velas, agora, self.intervalo_min)
        if not ruins.empty:
            self._quarentena(par, ruins, agora)
        novas = 0
        for dia, grupo in boas.groupby(boas["abertura_em"].dt.strftime("%Y-%m-%d")):
            caminho = self._arquivo(par, str(dia))
            existentes = com_lado(pd.read_parquet(caminho)) if caminho.exists() else None
            juntas = grupo if existentes is None else pd.concat([existentes, grupo], ignore_index=True)
            juntas = juntas.drop_duplicates("abertura_em", keep="first").sort_values("abertura_em")
            acrescentadas = len(juntas) - (0 if existentes is None else len(existentes))
            if acrescentadas:
                self._trocar(caminho, juntas[COLUNAS])
                novas += acrescentadas
        return novas

    @staticmethod
    def _trocar(caminho: Path, velas: pd.DataFrame) -> None:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        temporario = caminho.with_suffix(".tmp")
        velas.to_parquet(temporario, index=False, compression="zstd")
        os.replace(temporario, caminho)

    def _quarentena(self, par: str, ruins: pd.DataFrame, agora: datetime) -> None:
        arquivo = self.raiz / "quarentena" / f"{par}.jsonl"
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        with arquivo.open("a", encoding="utf-8") as saida:
            for registro in ruins.astype({"abertura_em": "string", "recebido_em": "string"}).to_dict("records"):
                saida.write(json.dumps({"quando": agora.isoformat(), **registro}, default=str) + "\n")

    def ler(self, par: str, inicio: datetime | None = None, fim: datetime | None = None,
            como_de: datetime | None = None) -> pd.DataFrame:
        """Velas de `inicio` até antes de `fim`, indexadas pela abertura.

        Com `como_de`, devolve só o que o MNEME já podia saber naquele instante: vela fechada e, se coletada ao vivo, já recebida.
        """
        arquivos = [a for a in self._dias(par)
                    if (inicio is None or a.stem >= f"{inicio:%Y-%m-%d}") and (fim is None or a.stem <= f"{fim:%Y-%m-%d}")]
        if not arquivos:
            return tabela([]).set_index("abertura_em")
        velas = pd.concat([com_lado(pd.read_parquet(a)) for a in arquivos], ignore_index=True).set_index("abertura_em").sort_index()
        if inicio is not None:
            velas = velas[velas.index >= pd.Timestamp(inicio)]
        if fim is not None:
            velas = velas[velas.index < pd.Timestamp(fim)]
        if como_de is not None:
            limite = pd.Timestamp(como_de)
            velas = velas[(velas.index + self.duracao <= limite) & (velas["recebido_em"].isna() | (velas["recebido_em"] <= limite))]
        return velas

    def ultima_abertura(self, par: str) -> datetime | None:
        arquivos = self._dias(par)
        if not arquivos:
            return None
        return pd.read_parquet(arquivos[-1], columns=["abertura_em"])["abertura_em"].max().to_pydatetime()

    def lacunas(self, par: str, inicio: datetime | None = None, fim: datetime | None = None) -> list[tuple[datetime, datetime, int]]:
        """Trechos sem vela entre a primeira e a última gravadas: (primeiro minuto faltando, último, quantos)."""
        aberturas = self.ler(par, inicio, fim).index
        if len(aberturas) < 2:
            return []
        saltos = pd.Series(aberturas[1:] - aberturas[:-1], index=aberturas[:-1])
        faltando = []
        for antes, salto in saltos[saltos > self.duracao].items():
            faltando.append(((antes + self.duracao).to_pydatetime(), (antes + salto - self.duracao).to_pydatetime(), int(salto / self.duracao) - 1))
        return faltando

    def resumo(self, par: str) -> dict:
        velas = self.ler(par)
        if velas.empty:
            return {"par": par, "velas": 0}
        return {"par": par, "velas": len(velas), "de": velas.index[0].isoformat(), "ate": velas.index[-1].isoformat(),
                "dias": len(self._dias(par)), "mb": round(sum(a.stat().st_size for a in self._dias(par)) / 1e6, 1),
                "lacunas": len(self.lacunas(par)), "ao_vivo": int(velas["recebido_em"].notna().sum())}


def agora_utc() -> datetime:
    return datetime.now(timezone.utc)


def dias_atras(dias: int) -> datetime:
    return agora_utc() - timedelta(days=dias)
