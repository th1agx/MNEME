"""Formato único das velas de 1 minuto e a validação aplicada antes de gravar."""

from __future__ import annotations

from datetime import datetime

import pandas as pd

UM_MINUTO = pd.Timedelta(minutes=1)
PRECOS = ["abertura", "maxima", "minima", "fechamento"]
VOLUMES = ["volume", "volume_cotacao", "volume_comprador"]
COLUNAS = ["abertura_em", *PRECOS, *VOLUMES, "negocios", "recebido_em", "origem"]


def tabela(linhas: list[dict]) -> pd.DataFrame:
    """Monta a tabela no formato do armazém. `recebido_em` vazio = histórico importado, não visto ao vivo."""
    velas = pd.DataFrame(linhas, columns=COLUNAS)
    for coluna in ("abertura_em", "recebido_em"):
        velas[coluna] = pd.to_datetime(velas[coluna], utc=True).astype("datetime64[ms, UTC]")
    for coluna in [*PRECOS, *VOLUMES]:
        velas[coluna] = pd.to_numeric(velas[coluna]).astype("float64")
    velas["negocios"] = pd.to_numeric(velas["negocios"]).astype("int64")
    velas["origem"] = velas["origem"].astype("string")
    return velas


def linha(abertura_ms: int, abertura, maxima, minima, fechamento, volume, volume_cotacao, negocios, volume_comprador,
          recebido_em: datetime | None, origem: str) -> dict:
    return {"abertura_em": pd.Timestamp(abertura_ms, unit="ms", tz="UTC"), "abertura": abertura, "maxima": maxima, "minima": minima,
            "fechamento": fechamento, "volume": volume, "volume_cotacao": volume_cotacao, "volume_comprador": volume_comprador,
            "negocios": negocios, "recebido_em": recebido_em, "origem": origem}


def validar(velas: pd.DataFrame, agora: datetime, intervalo_min: int = 1) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Separa as velas boas das ruins. Vela ruim nunca é corrigida: vai para a quarentena."""
    if intervalo_min <= 0:
        raise ValueError("O intervalo da vela deve ser positivo")
    duracao = pd.Timedelta(minutes=intervalo_min)
    fechamento_em = velas["abertura_em"] + duracao
    boa = (
        velas[PRECOS].notna().all(axis=1)
        & (velas[PRECOS] > 0).all(axis=1)
        & (velas["maxima"] >= velas[["abertura", "fechamento", "minima"]].max(axis=1))
        & (velas["minima"] <= velas[["abertura", "fechamento"]].min(axis=1))
        & (velas[VOLUMES] >= 0).all(axis=1)
        & (velas["volume_comprador"] <= velas["volume"])
        & (velas["negocios"] >= 0)
        & (velas["abertura_em"].dt.second == 0)
        & (velas["abertura_em"].dt.minute % intervalo_min == 0)
        & (fechamento_em <= pd.Timestamp(agora))  # vela ainda aberta ou no futuro não entra
    )
    return velas[boa], velas[~boa]
