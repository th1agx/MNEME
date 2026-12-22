"""O que cada técnica encontrou num tempo gráfico, para o painel desenhar, com o significado e o que disso chega à IA pelo dossiê.

Quem traça é o código, com as velas já fechadas. A IA lê o resultado em texto; ela não desenha.
"""

from __future__ import annotations

import pandas as pd

from mneme import indicadores as ind
from mneme.desenho import desenhar

from . import semantica as se
from .dossie import ALVO_MAXIMO_H1, NOMES

COM_LINHAS = ("1h", "15min")  # tempos em que linhas e Fibonacci entram no dossiê


def _ms(quando) -> int:
    return int(pd.Timestamp(quando).timestamp() * 1000)


def ler(ativo: str, tempo: str, velas: pd.DataFrame, versao: int = 2) -> dict:
    """`velas` são as de 1 minuto já fechadas, as mesmas que formam o dossiê. Na versão 1, linhas e Fibonacci não chegavam à IA."""
    d, maior = desenhar(velas, ativo, tempo), ind.reamostrar(velas, tempo)
    preco = float(velas["fechamento"].iloc[-1])
    alcance = ALVO_MAXIMO_H1 * float(ind.atr(ind.reamostrar(velas, "1h"), 14).iloc[-1])
    tracos = versao >= 2 and tempo in COM_LINHAS
    # mesma regra do dossiê: níveis de H1, M15 e M5, VWAP só de M5, e só o que está ao alcance de uma operação
    chega = lambda p, sempre=True: bool(tempo != "4h" and sempre and abs(p - preco) <= alcance)
    h = [{"grupo": "niveis", "chave": n.tipo, "nome": f"{'Suporte' if n.tipo == 'suporte' else 'Resistência'}, {n.toques} toques", "preco": n.preco, "ia": chega(n.preco)} for n in d.niveis]
    h += [{"grupo": "zonas", "chave": z["tipo"], "nome": z["tipo"], "preco": z["preco"], "ia": chega(z["preco"])} for z in d.zonas]
    h += [{"grupo": "referencias", "chave": k, "nome": k, "preco": p, "ia": chega(p, k != "VWAP" or tempo == "5min")} for k, p in d.referencias.items() if pd.notna(p)]
    h += [{"grupo": "fibonacci", "chave": f"Fibonacci {k}", "nome": f"Fibonacci {float(k) * 100:.1f}%".replace(".", ","), "preco": p, "ia": tracos} for k, p in d.fibonacci.items()]
    linhas = [{"tipo": x.tipo, "toques": x.toques, "inicio": _ms(x.inicio), "preco_inicio": x.preco_inicio, "fim": _ms(x.fim), "preco_fim": x.preco_fim, "ia": tracos} for x in d.linhas]

    achados = se.detectar(maior, tempo, d)
    enviados = {(x["tecnica"], x["detectou"]) for x in se.resumir(achados)}
    linha = lambda nome, achado, direcao, g, ia, chave=None: {"tecnica": nome, "achado": achado, "direcao": direcao, "significado": g["significado"], "vale": g["vale"], "limite": g["limite"], "ia": ia, "chave": chave}
    tabela = []
    for x in achados:
        medida = x["tecnica"] in ("adx", "rsi", "volume")
        traco = x["tecnica"] in ("fibonacci", "lta", "ltb")
        g = se.GLOSSARIO[x["tecnica"]]
        tabela.append(linha(g["nome"], x["detectou"], x["direcao"], g, tracos if traco else medida or (x["tecnica"], x["detectou"]) in enviados, "medidas" if medida else x["tecnica"]))
    for grupo, tecnica in (("niveis", "suporte_resistencia"), ("zonas", "fvg"), ("zonas", "order_block"), ("referencias", "poc_vwap")):
        g = se.GLOSSARIO[tecnica]
        itens = [x for x in h if x["grupo"] == grupo and (grupo != "zonas" or x["chave"].startswith("FVG") == (tecnica == "fvg"))]
        if itens:
            tabela.append(linha(g["nome"], f"{len(itens)} no gráfico, {sum(x['ia'] for x in itens)} ao alcance da IA", se.SEM, g, any(x["ia"] for x in itens)))
    return {"ate": d.ate, "horizontais": h, "linhas": linhas, "tabela": tabela, "nome": NOMES[tempo]}
