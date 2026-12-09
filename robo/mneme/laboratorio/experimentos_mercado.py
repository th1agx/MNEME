"""Pré-registro dos candidatos pesquisados em dezembro de 2026.

Não há resultado aqui. O laboratório mede cada candidato com a régua travada antes
de qualquer uso pelo motor, e uma pessoa é a única que pode promovê-lo.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from ..config import PASTA_DADOS

from .registro import Registro

REGISTRADAS_EM = datetime(2026, 12, 1, tzinfo=timezone.utc)


@dataclass(frozen=True)
class HipoteseMercado:
    codigo: str
    enunciado: str
    previsao: str
    rivais: tuple[str, ...]
    medida: str
    uso_se_confirmar: str
    registrada_em: datetime = REGISTRADAS_EM


HIPOTESES = (
    HipoteseMercado("FX-S1", "O cruzamento EMA 9/21 com VWAP é mais estável na sobreposição Londres–Nova Iorque.",
                    "O resultado líquido com atraso de 1 minuto supera o mesmo setup fora da janela, sem piorar no período selado.",
                    ("acaso", "regime", "custo", "causa_comum"), "Forex M5/M15, por dia, com custos e área selada.",
                    "Filtro em sombra; nunca horário fixo de operação real."),
    HipoteseMercado("FX-R1", "A reversão Bollinger + RSI funciona melhor quando a tendência H1 está lateral.",
                    "O filtro de inclinação H1 melhora a expectativa líquida e sobrevive a variações pequenas do limiar.",
                    ("acaso", "regime", "selecao", "causalidade_invertida"), "Forex M5/M15, walk-forward, placebo e teste de sensibilidade.",
                    "Desafiante em sombra, comparado com Bollinger + RSI sem filtro."),
    HipoteseMercado("CR-F1", "Desequilíbrio do livro e agressão concordantes antecipam retorno cripto de curto prazo.",
                    "A melhora continua após atraso de 1 minuto e desaparece ao embaralhar a direção do fluxo.",
                    ("olhar_o_futuro", "artefato_de_dado", "acaso", "custo"), "BTC/ETH/SOL M1/M5, dados recebidos, custos do livro e placebo.",
                    "Atributos do modelo em estudo; sem regra direcional isolada."),
    HipoteseMercado("CR-D1", "Funding e variação de open interest acrescentam poder preditivo fora da amostra.",
                    "O ganho incremental de AUC tem intervalo acima de zero e se mantém na área selada.",
                    ("regime", "causalidade_invertida", "acaso", "selecao"), "Comparação pareada de famílias de atributos em cripto.",
                    "Contexto do modelo em sombra; nunca sinal sozinho."),
    HipoteseMercado("FX-R2", "Tendência M15, tendência H1 e consenso de força do USD reduzem sinais Forex M5 frágeis.",
                    "A carteira desafiante supera o baseline em expectativa líquida, em cada metade do período novo e sem concentrar o resultado em um par.",
                    ("acaso", "regime", "selecao", "olhar_o_futuro", "artefato_de_dado", "custo"),
                    "EURUSD, GBPUSD e USDJPY M5; dados recebidos, payout de referência, walk-forward, placebo e área selada posterior ao registro.",
                    "Desafiante em sombra; nunca promoção automática.", datetime(2026, 12, 9, 2, 15, tzinfo=timezone.utc)),
)


def registrar(registro: Registro) -> int:
    """Acrescenta cada hipótese uma vez; tentativas anteriores continuam preservadas."""
    existentes = {linha["nome"] for linha in registro.todos("candidatos_mercado")}
    novas = 0
    for h in HIPOTESES:
        nome = f"hipótese {h.codigo}"
        if nome in existentes:
            continue
        resultado = asdict(h)
        resultado["registrada_em"] = h.registrada_em.isoformat()
        registro.anotar("candidatos_mercado", nome,
                        {"registradas_em": h.registrada_em.isoformat(), "so_dados_depois_de": h.registrada_em.isoformat()},
                        "sem-dados", {**resultado, "natureza": "hipotese", "situacao": "registrada, aguardando medição"},
                        quando=h.registrada_em)
        novas += 1
    return novas


def main() -> None:
    parser = argparse.ArgumentParser(prog="mneme.laboratorio.experimentos_mercado")
    parser.add_argument("--registro", default=str(PASTA_DADOS / "laboratorio" / "experimentos.jsonl"))
    args = parser.parse_args()
    print(f"{registrar(Registro(Path(args.registro)))} hipótese(s) registrada(s); {len(HIPOTESES)} candidata(s) no total.")


if __name__ == "__main__":
    main()
