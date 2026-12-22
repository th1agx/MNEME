"""Significado técnico de cada detecção do dossiê. Camada fixa, feita por código, entre a ferramenta e a IA.

1. detecção: o que a ferramenta achou, com o estado (confirmada, anulada, provisória).
2. significado: sentido técnico, quando vale e o limite. Está aqui e não muda de caso para caso.
3. interpretação: o peso que a IA dá no contexto. Ela pode descontar um sinal, não invertê-lo.
4. decisão: Long, Short ou Aguardar.

Ideias de referência, sem cópia de código: ciclo de vida das zonas (fortunato/pymarket-structure, MIT) e liquidez em topos
próximos e rompimento a favor ou contra a estrutura (joshyattridge/smart-money-concepts, MIT).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from mneme.leitura import atributos, pivos
from mneme.metodologias import eventos_de_liquidez

SEM = "sem direção"
MOVIMENTO_ANTES = 6  # velas olhadas antes de um padrão
PERNA_MINIMA_ATR = 3.0
LINHA_MAXIMA_ATR = 3.0
MACD_NEUTRO = 0.05
RECENTES = 6

_G = lambda nome, significado, vale, limite: {"nome": nome, "significado": significado, "vale": vale, "limite": limite}
GLOSSARIO = {
    "tendencia": _G("Tendência", "médias, estrutura e ADX apontam para o mesmo lado", "ADX de 25 ou mais", "é atrasada: confirma o que já andou"),
    "estrutura": _G("Estrutura", "topos e fundos mais altos são estrutura de alta; mais baixos, de baixa", "os dois últimos topos e fundos concordam", "o pivô só se confirma 3 velas depois"),
    "medidas": _G("ADX, RSI, volume e volatilidade", "ADX é a força, nunca o lado; RSI 70 ou mais é sobrecomprado, 30 ou menos é sobrevendido, entre os dois é neutro; volume é participação", "ADX acima de 25 indica tendência; volume acima de 1,5 vez dá peso a um rompimento", "nenhuma dá direção sozinha"),
    "adx": _G("ADX", "força do movimento, nunca o lado", "acima de 25 há tendência; abaixo de 20, lateral", "não diz se é alta ou baixa"),
    "rsi": _G("RSI", "ritmo do preço: 70 ou mais é sobrecomprado, 30 ou menos é sobrevendido, entre os dois é neutro", "extremos pesam mais em mercado lateral", "em tendência forte fica extremo por muito tempo; sozinho não é entrada"),
    "macd": _G("MACD", "acima do sinal, o impulso favorece alta; abaixo, favorece baixa", "quando concorda com a tendência", "é atrasado e troca muito em mercado lateral"),
    "volume": _G("Volume e volatilidade", "participação e agitação, nunca o lado", "volume acima de 1,5 vez dá peso a um rompimento", "volume alto também ocorre em exaustão"),
    "consolidacao": _G("Consolidação", "faixa estreita e sem tendência", "até o preço fechar fora da faixa", "não diz para que lado vai sair"),
    "engolfo_alta": _G("Engolfo de alta", "sinal de alta: a compra cobriu todo o corpo da vela vendedora anterior", "mais forte depois de queda ou sobre suporte", "vale para poucas velas"),
    "engolfo_baixa": _G("Engolfo de baixa", "sinal de baixa: a venda cobriu todo o corpo da vela compradora anterior", "mais forte depois de subida ou sob resistência", "vale para poucas velas"),
    "martelo": _G("Martelo", "pavio longo embaixo: depois de queda, sinal de alta; depois de subida, é o enforcado, alerta de baixa", "precisa de movimento claro antes e da vela seguinte", "sem movimento antes, não tem lado"),
    "estrela": _G("Estrela cadente", "pavio longo em cima: depois de subida, sinal de baixa; depois de queda, é o martelo invertido, alerta de alta", "precisa de movimento claro antes e da vela seguinte", "sem movimento antes, não tem lado"),
    "doji": _G("Doji", "indecisão: abertura e fechamento quase iguais", "só como aviso de pausa", "não tem lado"),
    "rompimento_alta": _G("Rompimento de resistência", "sinal de alta: fechou acima do último topo", "enquanto fecha acima do nível, melhor com volume", "se voltar para baixo em até 3 velas, vira falso rompimento"),
    "rompimento_baixa": _G("Rompimento de suporte", "sinal de baixa: fechou abaixo do último fundo", "enquanto fecha abaixo do nível, melhor com volume", "se voltar para cima em até 3 velas, vira falso rompimento"),
    "falso_rompimento_alta": _G("Falso rompimento para cima", "sinal de baixa: rompeu a resistência e fechou de volta abaixo dela", "enquanto o preço fica abaixo do nível", "um novo fechamento acima anula"),
    "falso_rompimento_baixa": _G("Falso rompimento para baixo", "sinal de alta: rompeu o suporte e fechou de volta acima dele", "enquanto o preço fica acima do nível", "um novo fechamento abaixo anula"),
    "varredura_topo": _G("Varredura de topo", "sinal de baixa: passou do topo anterior, pegou os stops e fechou de volta abaixo", "enquanto nenhum fechamento passa do topo varrido", "em tendência de alta forte pode ser só pausa"),
    "varredura_fundo": _G("Varredura de fundo", "sinal de alta: passou do fundo anterior, pegou os stops e fechou de volta acima", "enquanto nenhum fechamento passa do fundo varrido", "em tendência de baixa forte pode ser só pausa"),
    "lta": _G("LTA, linha de tendência de alta", "suporte inclinado: favorece alta enquanto o preço respeita a linha", "3 toques ou mais e preço até 3 ATR acima dela", "com 2 toques é provisória; fechar abaixo a invalida"),
    "ltb": _G("LTB, linha de tendência de baixa", "resistência inclinada: favorece baixa enquanto o preço respeita a linha", "3 toques ou mais e preço até 3 ATR abaixo dela", "com 2 toques é provisória; fechar acima a invalida"),
    "fibonacci": _G("Fibonacci", "mede quanto da última perna o preço devolveu e marca onde ele pode reagir; não é sinal de alta nem de baixa", "perna de 3 ATR ou mais, e só com outra evidência no mesmo preço", "muda quando surge um novo topo ou fundo"),
    "funding": _G("Funding", "taxa entre comprados e vendidos: positiva, os comprados pagam", "só extremos contam", "não prevê a próxima hora"),
    "open_interest": _G("Open interest", "contratos abertos. Cada contrato tem um comprado e um vendido: subir é posição nova dos dois lados, cair é posição fechada", "sempre junto com o preço e o volume", "não diz quem está ganhando nem o lado"),
    "agressao": _G("Agressão", "saldo das ordens a mercado: positivo, compradores mais agressivos; negativo, vendedores", "quando o preço anda junto", "já aconteceu e pode ter sido absorvida"),
    "velas": _G("Últimas velas", "dado bruto: corpo positivo é vela de alta, negativo é vela de baixa", "para ver sequência e ritmo", "uma vela isolada diz pouco"),
    "suporte_resistencia": _G("Suporte e resistência", "preço onde já houve reação", "até um fechamento além dele", "é lugar, não sinal de entrada"),
    "fvg": _G("FVG", "vão de 3 velas deixado por um movimento rápido. O de alta pode segurar o preço por baixo; o de baixa, por cima", "até um fechamento do outro lado do vão", "é lugar, não sinal; o já tocado vale menos"),
    "order_block": _G("Order block", "última vela contrária antes de um rompimento. O de alta pode segurar por baixo; o de baixa, por cima", "até um fechamento além da vela", "é lugar, não sinal de entrada"),
    "poc_vwap": _G("POC e VWAP", "preço de maior volume e preço médio do dia: referências de equilíbrio", "o dia inteiro", "não têm lado"),
}
NUNCA_TEM_DIRECAO = {"medidas", "adx", "rsi", "volume", "consolidacao", "doji", "fibonacci", "funding", "open_interest", "velas", "suporte_resistencia", "fvg", "order_block", "poc_vwap"}


def _p(x: float) -> str:
    return f"{float(f'{x:.6g}'):.10g}"


def _item(tecnica: str, detectou: str, direcao: str = SEM, **extra) -> dict:
    return {"tecnica": tecnica, "detectou": detectou, "direcao": direcao} | extra


def ler_fibonacci(niveis: dict[str, float], preco: float, atr: float) -> dict | None:
    """Reconstrói a perna pelos próprios níveis: sentido, extremos e quanto o preço já devolveu."""
    if not niveis or not atr > 0:
        return None
    ns = {float(k): v for k, v in niveis.items()}
    inclinacao = (ns[0.786] - ns[0.236]) / 0.55  # negativa quando a perna foi de alta
    if not inclinacao:
        return None
    fim = ns[0.236] - 0.236 * inclinacao
    inicio, tamanho = fim + inclinacao, abs(inclinacao) / atr
    devolveu = (preco - fim) / inclinacao
    perto = min(ns, key=lambda k: abs(ns[k] - preco))
    nome = f"Fibonacci da perna de {'alta' if inclinacao < 0 else 'baixa'} de {_p(inicio)} a {_p(fim)} ({tamanho:.1f} ATR)"
    if devolveu < 0:
        return _item("fibonacci", f"{nome}: preço já além do fim da perna, não usar", valida=False)
    estado = "; perna desfeita, não usar" if devolveu > 1 else "; perna curta, não usar" if tamanho < PERNA_MINIMA_ATR else ""
    return _item("fibonacci", f"{nome}: devolveu {devolveu * 100:.0f}%, nível mais perto {perto * 100:.1f}% em {_p(ns[perto])}{estado}", valida=not estado)


def ler_linha(tipo: str, toques: int, valor: float, preco: float, atr: float) -> dict:
    sobe = tipo == "LTA"
    distancia = (preco - valor) / atr
    respeitada = distancia > 0 if sobe else distancia < 0
    confirmada, longe = toques >= 3, abs(distancia) > LINHA_MAXIMA_ATR
    estado = "provisória" if not confirmada else "em teste" if not respeitada else "distante" if longe else "confirmada"
    vale = estado == "confirmada"
    direcao = ("alta" if sobe else "baixa") if vale else SEM
    return _item(tipo.lower(), f"{tipo} {estado}, {toques} toques, passa em {_p(valor)}; preço a {distancia:+.1f} ATR dela", direcao, valida=vale)


def _movimento(f: pd.Series, i: int, atr: float) -> tuple[float, str]:
    """Quanto o preço andou nas velas anteriores à vela `i`, em ATR."""
    antes = (f.iloc[i - 1] - f.iloc[max(0, i - 1 - MOVIMENTO_ANTES)]) / atr if i > 1 else 0.0
    return antes, "depois de queda" if antes <= -1 else "depois de subida" if antes >= 1 else "sem movimento claro antes"


def _varreduras(v: pd.DataFrame, a: pd.DataFrame, atr: float) -> list[dict]:
    """A mais recente de cada lado nas últimas velas, com o nível varrido e se ainda vale."""
    s = eventos_de_liquidez(v, a)["liq_varredura"]
    topos, fundos = (pivos(v)[k].dropna() for k in ("topo", "fundo"))
    saida = []
    for sinal, nome, coluna, pv, direcao in ((-1, "varredura_topo", "resistencia", topos, "baixa"), (1, "varredura_fundo", "suporte", fundos, "alta")):
        quando = s.iloc[-RECENTES:][lambda x: x == sinal]
        if quando.empty:
            continue
        i = quando.index[-1]
        nivel = float(a[coluna].shift()[i])
        depois = v["fechamento"][v.index > i]
        anulada = bool((depois > nivel).any() if sinal < 0 else (depois < nivel).any())
        juntos = int((abs(pv[pv.index < i].iloc[-20:] - nivel) <= 0.25 * atr).sum())
        lugar = "topo" if sinal < 0 else "fundo"
        saida.append(_item(nome, f"varredura de {lugar} às {i:%H:%M}: passou de {_p(nivel)} e fechou {'abaixo' if sinal < 0 else 'acima'}"
                                 + (f"; {juntos} {lugar}s juntos ali" if juntos > 1 else "") + ("; anulada por fechamento além do nível" if anulada else ""), SEM if anulada else direcao, valida=not anulada))
    return saida


def detectar(maior: pd.DataFrame, tempo: str, desenho=None, a: pd.DataFrame | None = None) -> list[dict]:
    """Detecções de um tempo gráfico, uma por técnica. `maior` só tem velas fechadas; `desenho` traz linhas e Fibonacci."""
    a = atributos(maior) if a is None else a
    u, f, i = a.iloc[-1], maior["fechamento"], len(maior) - 1
    atr, preco = float(u["atr_14"]), float(f.iloc[-1])
    lado = lambda x: "alta" if x > 0 else "baixa"
    n = lambda x, forma: "sem dado" if x is None or not math.isfinite(x) else format(float(x), forma)
    e = int(u["estrutura"])
    s = [_item("tendencia", f"tendência {u['tendencia']}", u["tendencia"] if u["tendencia"] in ("alta", "baixa") else SEM),
         _item("estrutura", {1: "topos e fundos mais altos", -1: "topos e fundos mais baixos", 0: "estrutura mista"}[e], lado(e) if e else SEM),
         _item("adx", f"ADX {n(u['adx'], '.0f')}"),
         _item("rsi", f"RSI {n(u['rsi_14'], '.0f')}, {'sobrecomprado' if u['rsi_14'] >= 70 else 'sobrevendido' if u['rsi_14'] <= 30 else 'neutro'}")]
    h = float(u["macd_hist"]) / atr if atr else float("nan")
    if math.isfinite(h):
        neutro = abs(h) < MACD_NEUTRO
        s.append(_item("macd", "MACD junto do sinal" if neutro else f"MACD {'acima' if h > 0 else 'abaixo'} do sinal ({h:+.2f} ATR)", SEM if neutro else lado(h)))
    s.append(_item("volume", f"volume {n(u['volume_relativo'], '.1f')} vez a média, volatilidade no percentil {n(u['volatilidade_percentil'] * 100, '.0f')}"))
    if u["consolidacao"]:
        s.append(_item("consolidacao", "faixa estreita, sem tendência"))
    antes, rotulo = _movimento(f, i, atr)
    if u["engolfo"]:
        nome = lado(u["engolfo"])
        s.append(_item(f"engolfo_{nome}", f"engolfo de {nome} na última vela, {rotulo}", nome))
    for nome, texto, favor in (("martelo", "martelo", "alta"), ("estrela", "estrela cadente", "baixa")):
        if u[nome]:
            contra = "baixa" if favor == "alta" else "alta"
            # martelo: depois de queda é alta, depois de subida é o enforcado. Estrela cadente: o espelho.
            direcao = SEM if abs(antes) < 1 else (favor if (antes < 0) == (favor == "alta") else contra)
            s.append(_item(nome, f"{texto} na última vela, {rotulo}", direcao))
    if u["doji"]:
        s.append(_item("doji", "doji na última vela"))
    if u["rompimento"]:
        nome = lado(u["rompimento"])
        relacao = "a favor da estrutura" if e and lado(e) == nome else "contra a estrutura" if e else "com estrutura mista"
        s.append(_item(f"rompimento_{nome}", f"a última vela fechou {'acima do último topo' if nome == 'alta' else 'abaixo do último fundo'}, {relacao}", nome))
    elif u["falso_rompimento"]:
        nome = lado(u["falso_rompimento"])
        s.append(_item(f"falso_rompimento_{nome}", f"rompeu para {'cima' if nome == 'alta' else 'baixo'} há pouco e fechou de volta", "baixa" if nome == "alta" else "alta"))
    if tempo in ("15min", "5min"):
        s += _varreduras(maior, a, atr)
    if desenho is not None:
        s += [ler_linha(l.tipo, l.toques, l.preco_fim, preco, atr) for l in desenho.linhas]
        fib = ler_fibonacci(desenho.fibonacci, preco, atr)
        s += [fib] if fib else []
    return s


def fvg_tocado(maior: pd.DataFrame, tipo: str, preco: float) -> bool:
    """O vão ainda ativo já foi visitado depois de nascer? A borda é a mínima (alta) ou a máxima (baixa) da terceira vela."""
    alta = "alta" in tipo
    serie = maior["minima"] if alta else maior["maxima"]
    nasceu = np.flatnonzero(np.isclose(serie.to_numpy(), preco, rtol=1e-9))
    depois = serie.iloc[nasceu[-1] + 1:] if len(nasceu) else serie.iloc[:0]
    return bool((depois <= preco).any() if alta else (depois >= preco).any())


def resumir(deteccoes: list[dict]) -> list[dict]:
    """Para o dossiê: junta as medidas sem lado numa linha e tira o que não achou nada."""
    medidas = [x["detectou"] for x in deteccoes if x["tecnica"] in ("adx", "rsi", "volume")]
    resto = [x for x in deteccoes if x["tecnica"] not in ("adx", "rsi", "volume") and not (x["tecnica"] in ("tendencia", "estrutura", "macd") and x["direcao"] == SEM)]
    return [_item("medidas", "; ".join(medidas)), *resto]


def glossario(tecnicas) -> dict[str, dict]:
    return {k: GLOSSARIO[k] for k in GLOSSARIO if k in set(tecnicas)}


def texto_do_glossario(g: dict[str, dict]) -> list[str]:
    return [f"- {x['nome']}: {x['significado']}. Vale: {x['vale']}. Limite: {x['limite']}." for x in g.values()]
