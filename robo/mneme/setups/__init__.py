"""Setups de trading tirados da base de conhecimento (`robo/conhecimento/`), cada um como regra testável.

Cada setup recebe as velas de 1 minuto e devolve, para cada vela, +1 (aposta que sobe), -1 (que desce) ou 0 (nada).
A decisão usa só a vela fechada e o passado; nada olha o futuro.
"""

from __future__ import annotations

from collections.abc import Callable
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from functools import partial
from ..laboratorio.fimathe import NOME as NOME_FIMATHE, configuracao as configurar_fimathe, sinais as fimathe


# ---------- indicadores ----------

def ema(serie: pd.Series, periodo: int) -> pd.Series:
    return serie.ewm(span=periodo, adjust=False).mean()


def rsi(fechamento: pd.Series, periodo: int) -> pd.Series:
    variacao = fechamento.diff()
    ganho = variacao.clip(lower=0).ewm(alpha=1 / periodo, adjust=False).mean()
    perda = (-variacao.clip(upper=0)).ewm(alpha=1 / periodo, adjust=False).mean()
    return 100 - 100 / (1 + ganho / perda.replace(0, np.nan))


def vwap_do_dia(velas: pd.DataFrame) -> pd.Series:
    tipico = (velas["maxima"] + velas["minima"] + velas["fechamento"]) / 3
    dia = velas.index.floor("D")
    return (tipico * velas["volume"]).groupby(dia).cumsum() / velas["volume"].groupby(dia).cumsum()


# ---------- padrões de vela ----------

def _corpo(v: pd.DataFrame) -> pd.Series:
    return v["fechamento"] - v["abertura"]


def engolfo(v: pd.DataFrame) -> pd.Series:
    """+1 engolfo de alta, -1 engolfo de baixa."""
    corpo, anterior = _corpo(v), _corpo(v).shift()
    alta = (anterior < 0) & (corpo > 0) & (v["fechamento"] >= v["abertura"].shift()) & (v["abertura"] <= v["fechamento"].shift())
    baixa = (anterior > 0) & (corpo < 0) & (v["fechamento"] <= v["abertura"].shift()) & (v["abertura"] >= v["fechamento"].shift())
    return alta.astype(int) - baixa.astype(int)


def pin_bar(v: pd.DataFrame) -> pd.Series:
    """+1 martelo (pavio de baixo ≥ 2× corpo e ≥ 60% da vela), -1 estrela cadente (o espelho)."""
    amplitude = (v["maxima"] - v["minima"]).replace(0, np.nan)
    corpo = _corpo(v).abs()
    pavio_baixo = v[["abertura", "fechamento"]].min(axis=1) - v["minima"]
    pavio_cima = v["maxima"] - v[["abertura", "fechamento"]].max(axis=1)
    martelo = (pavio_baixo >= 2 * corpo) & (pavio_baixo / amplitude >= 0.6)
    estrela = (pavio_cima >= 2 * corpo) & (pavio_cima / amplitude >= 0.6)
    return martelo.astype(int) - estrela.astype(int)


# ---------- suporte e resistência ----------

def niveis(v: pd.DataFrame, tempo: str = "15min", lados: int = 3) -> tuple[pd.Series, pd.Series]:
    """Último fundo (suporte) e último topo (resistência) de pivôs no tempo maior, só depois de confirmados."""
    maior = v.resample(tempo, label="left", closed="left").agg({"maxima": "max", "minima": "min"}).dropna()
    janela = 2 * lados + 1
    topo = maior["maxima"].where(maior["maxima"] == maior["maxima"].rolling(janela, center=True).max())
    fundo = maior["minima"].where(maior["minima"] == maior["minima"].rolling(janela, center=True).min())
    # Confirmado só quando fecham `lados` velas à direita do pivô, mais a própria vela do tempo maior.
    atraso = pd.Timedelta(tempo) * (lados + 1)
    topo.index = topo.index + atraso
    fundo.index = fundo.index + atraso
    suporte = fundo.dropna().reindex(v.index, method="ffill")
    resistencia = topo.dropna().reindex(v.index, method="ffill")
    return suporte, resistencia


def toque(v: pd.DataFrame, distancia: float = 0.001) -> tuple[pd.Series, pd.Series]:
    """Vela que encostou no suporte (ou na resistência) e fechou do lado certo."""
    suporte, resistencia = niveis(v)
    no_suporte = (v["minima"] <= suporte * (1 + distancia)) & (v["fechamento"] > suporte)
    na_resistencia = (v["maxima"] >= resistencia * (1 - distancia)) & (v["fechamento"] < resistencia)
    return no_suporte, na_resistencia


# ---------- setups ----------

def sr_rejeicao(v: pd.DataFrame) -> pd.Series:
    """Rejeição no nível: martelo ou engolfo de alta no suporte = sobe; estrela ou engolfo de baixa na resistência = desce."""
    no_suporte, na_resistencia = toque(v)
    gatilho = engolfo(v) + pin_bar(v)
    return (no_suporte & (gatilho > 0)).astype(int) - (na_resistencia & (gatilho < 0)).astype(int)


def sr_rejeicao_tendencia(v: pd.DataFrame) -> pd.Series:
    """Rejeição no nível só a favor da EMA 10 (subindo para compra, caindo para venda)."""
    inclinacao = ema(v["fechamento"], 10).diff()
    sinal = sr_rejeicao(v)
    return sinal.where(((sinal > 0) & (inclinacao > 0)) | ((sinal < 0) & (inclinacao < 0)), 0)


def rsi4_80_20(v: pd.DataFrame) -> pd.Series:
    """RSI de 4 períodos saindo da sobrevenda (cruza 20 para cima) = sobe; saindo da sobrecompra (cruza 80 para baixo) = desce."""
    r = rsi(v["fechamento"], 4)
    return ((r.shift() < 20) & (r >= 20)).astype(int) - ((r.shift() > 80) & (r <= 80)).astype(int)


def bollinger_rsi(v: pd.DataFrame) -> pd.Series:
    """Fechou de volta para dentro da banda de Bollinger (20, 2) com RSI 14 em sobrevenda/sobrecompra."""
    media = v["fechamento"].rolling(20).mean()
    desvio = v["fechamento"].rolling(20).std()
    baixa, alta = media - 2 * desvio, media + 2 * desvio
    r = rsi(v["fechamento"], 14)
    volta_de_baixo = (v["fechamento"].shift() < baixa.shift()) & (v["fechamento"] >= baixa) & (r < 35)
    volta_de_cima = (v["fechamento"].shift() > alta.shift()) & (v["fechamento"] <= alta) & (r > 65)
    return volta_de_baixo.astype(int) - volta_de_cima.astype(int)


def sobreposicao_londres_nova_york(momentos: pd.DatetimeIndex) -> pd.Series:
    """Janela em que Londres e Nova Iorque estão abertas, convertida por fuso e não por UTC fixo."""
    indice = pd.DatetimeIndex(momentos)
    if indice.tz is None:
        raise ValueError("Os momentos precisam ter fuso horário.")
    londres = indice.tz_convert(ZoneInfo("Europe/London"))
    nova_york = indice.tz_convert(ZoneInfo("America/New_York"))
    aberta_londres = (londres.hour >= 8) & (londres.hour < 16)
    aberta_nova_york = (nova_york.hour >= 8) & (nova_york.hour < 17)
    return pd.Series(aberta_londres & aberta_nova_york, index=indice)


def ema_9_21_vwap_sobreposicao_londres_nova_york(v: pd.DataFrame) -> pd.Series:
    """Candidata Forex: cruzamento EMA/VWAP apenas na sobreposição Londres–Nova Iorque."""
    return ema_9_21_vwap(v).where(sobreposicao_londres_nova_york(v.index), 0)


def bollinger_rsi_regime_lateral_h1(v: pd.DataFrame, inclinacao_max: float = 0.002, barras: int = 3) -> pd.Series:
    """Candidata: reversão de Bollinger/RSI só quando a EMA H1 estava lateral ao fechar.

    Os limiares são a especificação inicial do experimento, não configuração operacional.
    """
    h1 = _velas_fechadas(v, "60min")
    media = ema(h1["fechamento"], 20)
    lateral = media.pct_change(barras).abs().le(inclinacao_max)
    lateral.index = lateral.index + pd.Timedelta(minutes=59)
    conhecido = lateral.reindex(v.index, method="ffill").fillna(False)
    return bollinger_rsi(v).where(conhecido, 0)


def ema_9_21_vwap(v: pd.DataFrame) -> pd.Series:
    """EMA 9 cruza a EMA 21 para cima com preço acima da VWAP = sobe; o espelho = desce."""
    rapida, lenta = ema(v["fechamento"], 9), ema(v["fechamento"], 21)
    vwap = vwap_do_dia(v)
    cruza_cima = (rapida.shift() <= lenta.shift()) & (rapida > lenta) & (v["fechamento"] > vwap)
    cruza_baixo = (rapida.shift() >= lenta.shift()) & (rapida < lenta) & (v["fechamento"] < vwap)
    return cruza_cima.astype(int) - cruza_baixo.astype(int)


def so_engolfo(v: pd.DataFrame) -> pd.Series:
    return engolfo(v)


def so_pin_bar(v: pd.DataFrame) -> pd.Series:
    return pin_bar(v)


def tres_velas(v: pd.DataFrame) -> pd.Series:
    """Três velas seguidas da mesma cor = aposta que continua."""
    cor = np.sign(_corpo(v))
    soma = cor.rolling(3).sum()
    return (soma == 3).astype(int) - (soma == -3).astype(int)


def reversao_movimento_forte(v: pd.DataFrame) -> pd.Series:
    """Estudo acadêmico (Bitcoin, 2021): movimento de 1 h acima de 2 desvios tende a voltar. Aposta na volta."""
    retorno_hora = v["fechamento"].pct_change(60)
    desvio = retorno_hora.rolling(24 * 60).std()
    return (retorno_hora < -2 * desvio).astype(int) - (retorno_hora > 2 * desvio).astype(int)


# ---------- fluxo em múltiplos tempos ----------

def _velas_fechadas(v: pd.DataFrame, tempo: str) -> pd.DataFrame:
    """OHLCV no tempo maior, descartando o bloco ainda em formação."""
    minutos = int(pd.Timedelta(tempo) / pd.Timedelta(minutes=1))
    grupos = v.resample(tempo, label="left", closed="left")
    maior = grupos.agg({"abertura": "first", "maxima": "max", "minima": "min", "fechamento": "last", "volume": "sum"})
    return maior[grupos["fechamento"].count() == minutos]


def _h1_e_m15(v: pd.DataFrame) -> tuple[pd.DataFrame, pd.DatetimeIndex, pd.Series]:
    """Retorna M15, seus fechamentos e a direção H1 já conhecida naquele instante."""
    h1 = _velas_fechadas(v, "60min")
    rapida, lenta = ema(h1["fechamento"], 20), ema(h1["fechamento"], 50)
    fluxo = ((rapida > lenta) & (rapida.diff() > 0)).astype(int) - ((rapida < lenta) & (rapida.diff() < 0)).astype(int)
    fluxo.index = fluxo.index + pd.Timedelta(minutes=59)  # a H1 só existe quando fecha
    m15 = _velas_fechadas(v, "15min")
    fecha_m15 = pd.DatetimeIndex(m15.index + pd.Timedelta(minutes=14))
    return m15, fecha_m15, fluxo.reindex(fecha_m15, method="ffill").fillna(0).astype(int)


def _publicar_m15(v: pd.DataFrame, sinais: pd.Series, fechamentos: pd.DatetimeIndex) -> pd.Series:
    """O sinal aparece no relógio de 1 minuto apenas após o fechamento da M15."""
    saida = pd.Series(0, index=v.index, dtype="int8")
    validos = fechamentos.isin(saida.index)
    saida.loc[fechamentos[validos]] = sinais.to_numpy(dtype="int8")[validos]
    return saida


def fluxo_h1_pullback_m15(v: pd.DataFrame) -> pd.Series:
    """Candidata: tendência H1 e retomada M15 após pullback de até três velas."""
    m15, fechamentos, fluxo = _h1_e_m15(v)
    rapida, lenta = ema(m15["fechamento"], 9), ema(m15["fechamento"], 21)
    tocou_abaixo = (m15["minima"] <= lenta).rolling(3, min_periods=1).max().astype(bool)
    tocou_acima = (m15["maxima"] >= lenta).rolling(3, min_periods=1).max().astype(bool)
    alta = (fluxo.to_numpy() == 1) & tocou_abaixo & (m15["fechamento"] > rapida) & (m15["fechamento"] > m15["abertura"])
    baixa = (fluxo.to_numpy() == -1) & tocou_acima & (m15["fechamento"] < rapida) & (m15["fechamento"] < m15["abertura"])
    sinal = alta.astype(int) - baixa.astype(int)
    return _publicar_m15(v, sinal.where(sinal.ne(sinal.shift()), 0), fechamentos)


def rompimento_h1_reteste_m15(v: pd.DataFrame) -> pd.Series:
    """Candidata: rompimento de nível H1 e reteste M15 nos quatro candles seguintes."""
    m15, fechamentos, fluxo = _h1_e_m15(v)
    h1 = _velas_fechadas(v, "60min")
    niveis = pd.DataFrame({
        "resistencia": h1["maxima"].rolling(20).max().shift(1),
        "suporte": h1["minima"].rolling(20).min().shift(1),
    }, index=h1.index + pd.Timedelta(minutes=59)).reindex(fechamentos, method="ffill")
    niveis.index = m15.index  # depois do alinhamento por fechamento, compara com a própria vela M15
    rompe_alta = m15["fechamento"] > niveis["resistencia"].to_numpy()
    rompe_baixa = m15["fechamento"] < niveis["suporte"].to_numpy()
    nivel_alta = niveis["resistencia"].where(rompe_alta).ffill(limit=4)
    nivel_baixa = niveis["suporte"].where(rompe_baixa).ffill(limit=4)
    alta = ((fluxo.to_numpy() == 1) & rompe_alta.shift(1).rolling(4, min_periods=1).max().astype(bool) & ~rompe_alta
            & (m15["minima"] <= nivel_alta) & (m15["fechamento"] > nivel_alta) & (m15["fechamento"] > m15["abertura"]))
    baixa = ((fluxo.to_numpy() == -1) & rompe_baixa.shift(1).rolling(4, min_periods=1).max().astype(bool) & ~rompe_baixa
             & (m15["maxima"] >= nivel_baixa) & (m15["fechamento"] < nivel_baixa) & (m15["fechamento"] < m15["abertura"]))
    sinal = alta.astype(int) - baixa.astype(int)
    return _publicar_m15(v, sinal.where(sinal.ne(sinal.shift()), 0), fechamentos)


SETUPS: dict[str, Callable[[pd.DataFrame], pd.Series]] = {
    NOME_FIMATHE: fimathe,
    "Rejeição em suporte/resistência": sr_rejeicao,
    "Rejeição em S/R a favor da EMA 10": sr_rejeicao_tendencia,
    "RSI 4 saindo de 80/20": rsi4_80_20,
    "Bollinger + RSI (volta para a banda)": bollinger_rsi,
    "Bollinger + RSI em regime lateral H1": bollinger_rsi_regime_lateral_h1,
    "Cruzamento EMA 9/21 + VWAP": ema_9_21_vwap,
    "EMA 9/21 + VWAP na sobreposição Londres-Nova Iorque": ema_9_21_vwap_sobreposicao_londres_nova_york,
    "Engolfo (sozinho)": so_engolfo,
    "Martelo / estrela cadente (sozinho)": so_pin_bar,
    "Três velas da mesma cor (continua)": tres_velas,
    "Reversão após movimento forte de 1 h": reversao_movimento_forte,
    "Fluxo H1 + pullback M15": fluxo_h1_pullback_m15,
    "Rompimento H1 + reteste M15": rompimento_h1_reteste_m15,
}


def setups_configurados(configuracoes: dict | None = None, par: str | None = None) -> dict:
    """Mesmo catálogo; Fimathe só participa com regra completa e contrato do ativo correto."""
    registro = {nome: funcao for nome, funcao in SETUPS.items() if nome != NOME_FIMATHE}
    regra = configurar_fimathe(configuracoes, par)
    if regra is not None:
        registro[NOME_FIMATHE] = partial(fimathe, regra=regra)
    return registro


def medir(v: pd.DataFrame, sinal: pd.Series, minutos: int) -> tuple[int, float, float, float]:
    """Medição antiga e otimista: sobrepõe sinais e entra no fechamento. Para resultados, use `mneme.laboratorio`. Empates não contam.

    Devolve (sinais, acerto %, acerto na 1ª metade %, acerto na 2ª metade %).
    """
    futuro = v["fechamento"].shift(-minutos) - v["fechamento"]
    validos = (sinal != 0) & futuro.notna() & (futuro != 0)
    ganhou = (np.sign(futuro[validos]) == sinal[validos]).to_numpy()
    if len(ganhou) == 0:
        return 0, float("nan"), float("nan"), float("nan")
    metade = len(ganhou) // 2
    return len(ganhou), ganhou.mean() * 100, ganhou[:metade].mean() * 100, ganhou[metade:].mean() * 100
