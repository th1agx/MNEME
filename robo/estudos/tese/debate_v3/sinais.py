"""Dossiê da terceira versão: todo sinal com direção, com força, preço e o que o anula; condições de invalidação já conferidas; qualidade das evidências.

A detecção e o significado continuam em `debate/`. Forças, grupos e faixas são convenções do Adendo 4: medem coerência, não chance de acerto.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, fields

import pandas as pd

from debate import dossie as ds
from debate.dados import Dados
from debate.semantica import GLOSSARIO
from mneme import indicadores as ind
from mneme.leitura import atributos

SEM = ds.SEM
NOMES_DA_FORCA = {3: "forte", 2: "média", 1: "fraca"}
FORCA = {"tendencia": 3, "rompimento": 3, "falso_rompimento": 3, "varredura": 3, "lta": 3, "ltb": 3, "estrutura": 2, "engolfo": 2, "martelo": 2, "estrela": 2, "macd": 1, "agressao": 1}
FAMILIA = {"tendencia": "tendência", "estrutura": "tendência", "macd": "tendência", "lta": "tendência", "ltb": "tendência", "rompimento": "evento", "falso_rompimento": "evento",
           "varredura": "evento", "engolfo": "vela", "martelo": "vela", "estrela": "vela", "agressao": "fluxo"}
ORDEM_DO_TEMPO = ["M15", "H1", "H4", "M5", ""]
PRINCIPAIS = 3


@dataclass
class Dossie3(ds.Dossie):
    sinais: list[dict] = field(default_factory=list)
    condicoes: list[dict] = field(default_factory=list)


def _base(tecnica: str) -> str:
    return re.sub(r"_(alta|baixa|topo|fundo)$", "", tecnica)


def forca(tecnica: str, tempo: str) -> int:
    return max(1, FORCA[_base(tecnica)] - (tempo == "M5"))


def familia(tecnica: str) -> str:
    return FAMILIA[_base(tecnica)]


def contrarias_principais(sinais: list[dict], direcao: str) -> list[dict]:
    if direcao not in ("alta", "baixa"):
        return []
    contra = sorted((s for s in sinais if s["direcao"] not in (direcao, SEM)), key=lambda s: (-s["forca"], ORDEM_DO_TEMPO.index(s["tempo"])))
    return [s for s in contra if s["forca"] >= 2][:PRINCIPAIS] or contra[:1]


def qualidade(sinais: list[dict], direcao: str) -> dict:
    """Sinais parecidos formam um grupo só. Cada grupo fica com o lado do sinal mais forte dele, ou com nenhum no empate."""
    if direcao not in ("alta", "baixa"):
        return {"saldo": 0, "nome": "sem direção", "maximo": 50}
    grupos: dict[tuple, dict] = {}
    for s in sinais:
        g = grupos.setdefault((s["bloco"], s["familia"]), {"alta": 0, "baixa": 0})
        g[s["direcao"]] = max(g[s["direcao"]], s["forca"])
    outro = "baixa" if direcao == "alta" else "alta"
    voto = {k: (g[direcao] > g[outro]) - (g[direcao] < g[outro]) for k, g in grupos.items()}
    saldo = sum(voto.values())
    nos_dois = all(sum(v for (b, _), v in voto.items() if b == bloco) > 0 for bloco in ("contexto", "agora"))
    contraria_forte = any(s["direcao"] == outro and s["forca"] == 3 for s in sinais)
    if saldo <= 0:
        return {"saldo": saldo, "nome": "equilibrada", "maximo": 60}
    if saldo < 3 or not nos_dois:
        return {"saldo": saldo, "nome": "leve", "maximo": 70}
    return {"saldo": saldo, "nome": "clara", "maximo": 80} if contraria_forte else {"saldo": saldo, "nome": "muito clara", "maximo": 85}


def aconteceu(c: dict) -> bool:
    return c["valor"] > c["limite"] if c["sentido"] == "alta" else c["valor"] < c["limite"]


def _referencia(x: dict, v: pd.DataFrame, a: pd.DataFrame) -> tuple[float, str, str, bool]:
    """Preço do sinal, o que esse preço é, o que anula o sinal e se esse preço é o próprio limite."""
    u, vela, t, tempo = a.iloc[-1], v.iloc[-1], _base(x["tecnica"]), x["tempo"]
    alta, fecha = x["direcao"] == "alta", float(v["fechamento"].iloc[-1])
    alem = lambda p: f"{tempo} fechar {'abaixo' if alta else 'acima'} de {ds._n(p, 8)}"
    if t == "estrutura":
        p = float(u["suporte"] if alta else u["resistencia"])
        return p, "último fundo" if alta else "último topo", alem(p), True
    if t in ("lta", "ltb", "varredura"):
        p = float(re.search(r"(?:passa em|passou de) ([\d.]+)", x["detectou"])[1])
        return p, "nível varrido" if t == "varredura" else "linha", alem(p), True
    if t in ("rompimento", "falso_rompimento"):
        p = float(a["resistencia" if x["tecnica"].endswith("alta") else "suporte"].iloc[-2])
        return p, "nível rompido", alem(p), True
    if t in ("engolfo", "martelo", "estrela"):
        return fecha, "fechamento da vela", alem(float(vela["minima"] if alta else vela["maxima"])), False
    if t == "tendencia":
        return fecha, "último fechamento", f"a média de 9 cruzar a de 21 em {tempo} (hoje {ds._n(u['ema_9'], 8)} e {ds._n(u['ema_21'], 8)})", False
    return fecha, "último fechamento", f"o MACD de {tempo} cruzar o sinal", False


def _sinais(d: ds.Dossie, maiores: dict, tabela: dict) -> tuple[list[dict], list[dict]]:
    """A tabela de sinais e as detecções revistas: sinal que o último fechamento já anulou perde o lado."""
    linhas, revistas = [], []
    for x in d.deteccoes:
        if x["direcao"] == SEM:
            revistas.append(x)
            continue
        if x["tecnica"] == "agressao":
            preco, ref, anula = d.preco, "preço atual", "o saldo de 15 minutos mudar de lado"
        else:
            preco, ref, anula, limite = _referencia(x, maiores[x["tempo"]], tabela[x["tempo"]])
            fecha = float(maiores[x["tempo"]]["fechamento"].iloc[-1])
            if limite and (fecha < preco if x["direcao"] == "alta" else fecha > preco):
                revistas.append(x | {"direcao": SEM, "detectou": f"{x['detectou']}; já anulado: fechou {'abaixo' if x['direcao'] == 'alta' else 'acima'} de {ds._n(preco, 8)} ({ref})"})
                continue
        revistas.append(x)
        linhas.append({"id": x["id"], "tempo": x["tempo"], "tecnica": x["tecnica"], "direcao": x["direcao"], "forca": forca(x["tecnica"], x["tempo"]), "preco": ds._n(preco, 8),
                       "referencia": ref, "anula": anula, "significado": GLOSSARIO[x["tecnica"]]["significado"], "detectou": x["detectou"],
                       "bloco": "contexto" if x["tempo"] in ("H4", "H1") else "agora", "familia": familia(x["tecnica"])})
    return linhas, revistas


def _condicoes(d: ds.Dossie, maiores: dict, tabela: dict, agressao: float) -> tuple[list[dict], list[dict]]:
    """Só o que ainda não aconteceu. Cada plano recebe os fechamentos de M15 que ficam entre a entrada e o stop dele."""
    fecha, achados = float(maiores["M15"]["fechamento"].iloc[-1]), {}

    def nivel(n: dict, sentido: str):
        c = {"tipo": "fechamento", "tempo": "M15", "nivel": n["id"], "limite": n["preco"], "valor": fecha, "sentido": sentido,
             "texto": f"M15 fechar {'acima' if sentido == 'alta' else 'abaixo'} de {n['id']} ({n['preco']})"}
        return None if aconteceu(c) else achados.setdefault((n["id"], sentido), c)

    planos = []
    for p in d.planos:
        dentro = [n for n in d.niveis if min(p["entrada"], p["stop"]) < n["preco"] < max(p["entrada"], p["stop"])]
        dentro = sorted(dentro, key=lambda n: abs(n["preco"] - p["stop"]))
        cs = [c for n in dentro if (c := nivel(n, "baixa" if p["lado"] > 0 else "alta"))][:2]
        if cs:  # sem condição possível, a tese do plano já nasce inválida
            planos.append((p, cs))
    usadas = [c for _, cs in planos for c in cs]
    acima, abaixo = [n for n in d.niveis if n["preco"] > fecha], [n for n in d.niveis if n["preco"] < fecha]
    usadas += [c for n, s in [(n, "alta") for n in acima[:1]] + [(n, "baixa") for n in abaixo[-1:]] if (c := nivel(n, s))]
    for tempo in ("H1", "M15", "M5"):
        h = float(tabela[tempo]["macd_hist"].iloc[-1])
        if h:
            usadas.append({"tipo": "macd", "tempo": tempo, "nivel": "", "limite": 0.0, "valor": h, "sentido": "baixa" if h > 0 else "alta",
                           "texto": f"MACD de {tempo} cruzar para {'baixo' if h > 0 else 'cima'} do sinal"})
    for s, limite in (("alta", ds.AGRESSAO_NEUTRA), ("baixa", -ds.AGRESSAO_NEUTRA)):
        usadas.append({"tipo": "agressao", "tempo": "", "nivel": "", "limite": limite, "valor": agressao, "sentido": s,
                       "texto": f"agressão de 15 minutos passar para {limite:+.2f} ou {'mais' if s == 'alta' else 'menos'} (hoje {agressao:+.2f})"})
    unicas = list({id(c): c for c in usadas if not aconteceu(c)}.values())
    for i, c in enumerate(unicas, 1):
        c["id"] = f"C{i}"
    return [p | {"invalida": [c["id"] for c in cs]} for p, cs in planos], unicas


def _texto(d: ds.Dossie, deteccoes: list[dict], sinais: list[dict], planos: list[dict], condicoes: list[dict]) -> str:
    """Parte do texto original: troca as detecções pela tabela e acrescenta as condições. O resto do dossiê não muda."""
    cabeca, resto = d.texto.split("\nDETECÇÕES", 1)
    glossario_em_diante = resto.split("\nGLOSSÁRIO", 1)[1]
    meio = glossario_em_diante.split("\nPLANOS", 1)[0]
    com_lado = {s["id"] for s in sinais}
    do_lado = lambda lado: ", ".join(s["id"] for s in sinais if s["direcao"] == lado) or "nenhum"
    meio = re.sub(r"sinais de alta: [^\n]*", f"sinais de alta: {do_lado('alta')}; sinais de baixa: {do_lado('baixa')}", meio)
    por_id = {p["id"]: p for p in planos}
    linhas = ["SINAIS COM DIREÇÃO (completo): id | tempo | direção | força | achado | preço | até quando vale"]
    for bloco in ("contexto", "agora"):
        linhas.append("CONTEXTO (H4 e H1)" if bloco == "contexto" else "AGORA (M15 e M5)")
        linhas += [f"{s['id']} | {s['tempo'] or '15 min'} | {s['direcao']} | {NOMES_DA_FORCA[s['forca']]} | {s['detectou']} | {s['preco']} ({s['referencia']}) | vale hoje; deixará de valer se {s['anula']}"
                   for s in sinais if s["bloco"] == bloco] or ["nenhum"]
    linhas += ["", "SEM DIREÇÃO (só reforça ou enfraquece)"] + [f"{x['id']}: {x['tempo'] + ': ' if x['tempo'] else ''}{x['detectou']}" for x in deteccoes if x["id"] not in com_lado]
    plano = [f"{p['id']}: {'Long' if p['lado'] > 0 else 'Short'} {p['tipo']}, entrada {p['entrada']}, stop {p['stop']}, alvo {p['alvo']}, ganho sobre risco {p['rr']} já com custo, "
             f"custo {p['custo_r']} R, níveis no caminho {p['obstaculos']}, invalidação por {' ou '.join(p['invalida'])}" for p in por_id.values()] or ["nenhum plano viável agora"]
    novo = "\n".join([*linhas, "", "GLOSSÁRIO" + meio + "\nCONDIÇÕES (nenhuma aconteceu ainda; as de baixa invalidam um Long, as de alta invalidam um Short)",
                      *[f"{c['id']} | {c['sentido']} | {c['texto']}" for c in condicoes], "", "PLANOS", *plano])
    return cabeca + "\n" + novo.replace("<", "(").replace(">", ")")


def montar(ativo: str, momento: pd.Timestamp, dados: Dados) -> Dossie3:
    d = ds.montar(ativo, momento, dados)
    maiores = {nome: ind.reamostrar(dados.velas, t) for t, nome in ds.NOMES.items()}
    tabela = {nome: atributos(m) for nome, m in maiores.items()}
    sinais, deteccoes = _sinais(d, maiores, tabela)
    planos, condicoes = _condicoes(d, maiores, tabela, ds._agressao(dados.velas, 15))
    base = {f.name: getattr(d, f.name) for f in fields(ds.Dossie)}
    return Dossie3(**(base | {"planos": planos, "texto": _texto(d, deteccoes, sinais, planos, condicoes), "versao": 3, "deteccoes": deteccoes, "direcoes": {x["id"]: x["direcao"] for x in deteccoes},
                              "evidencias": {x["id"]: (x["tempo"] + ": " if x["tempo"] else "") + x["detectou"] for x in deteccoes}}), sinais=sinais, condicoes=condicoes)


