"""Duas carteiras Forex em sombra: baseline e filtro H1, sem enviar ordens."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from scipy.stats import beta, binomtest

from .modalidades import liquidar_fixa

PARES = {"EURUSD", "GBPUSD", "USDJPY"}
P0 = 1 / 1.85
ALFA = 0.05
BRASILIA = ZoneInfo("America/Sao_Paulo")
CABECALHO = [
    "Entrada BRT", "Fechamento BRT", "Paridade", "Timeframe", "Modalidade", "Carteira", "Direção", "Resultado",
    "P&L simulado", "Preço entrada", "Preço saída", "Motivo saída", "Expiração/limite (min)",
    "Direção USD", "Tendência H1", "Preço vs EMA H1 (%)", "Inclinação EMA H1",
    "Indicadores entrada (JSON)", "Exposição USD aberta na entrada",
    "Inverteu direção no mesmo par em menos de 60 min (sim/não)", "Filtro", "Motivo do bloqueio",
]


def classificar_dolar(ativo: str, direcao: int) -> str:
    """`direcao` positiva compra o par; negativa vende o par."""
    if ativo not in PARES or direcao not in (-1, 1):
        raise ValueError(f"Paridade/direção fora do escopo: {ativo} {direcao}")
    alta = direcao == 1 if ativo == "USDJPY" else direcao == -1
    return "USD alta" if alta else "USD baixa"


def _m15_fechadas(velas_m1: pd.DataFrame, entrada: pd.Timestamp) -> pd.DataFrame:
    """Agrega apenas M1 já fechadas e recebidas quando a decisão foi tomada."""
    obrigatorias = {"abertura", "maxima", "minima", "fechamento", "recebido_em"}
    if velas_m1.empty or not obrigatorias.issubset(velas_m1.columns):
        return pd.DataFrame()
    instante = pd.Timestamp(entrada)
    v = velas_m1.copy().sort_index()
    recebido = pd.to_datetime(v["recebido_em"], utc=True)
    v = v[(v.index + pd.Timedelta(minutes=1) <= instante) & (recebido <= instante)]
    if v.empty:
        return pd.DataFrame()
    grupos = v.resample("15min", label="left", closed="left")
    m15 = grupos.agg({"abertura": "first", "maxima": "max", "minima": "min", "fechamento": "last"})
    completos = grupos["fechamento"].count().eq(15)
    return m15.loc[completos & (m15.index + pd.Timedelta(minutes=15) <= instante)].dropna()


def avaliar_regime_m15(velas_m1: pd.DataFrame, entrada: pd.Timestamp) -> dict:
    """Classifica uma tendência M15 utilizável, sem consultar velas futuras.

    O experimento só admite tendência com EMA 9/21 alinhada e volatilidade ATR
    entre os percentis 15 e 85 da própria janela recente. Fora disso é veto,
    não uma previsão.
    """
    m15 = _m15_fechadas(velas_m1, entrada)
    if len(m15) < 22:
        return {"direcao": 0, "motivo": f"M15 exige 22 candles fechados; há {len(m15)}"}
    fechamento = m15["fechamento"].astype(float)
    ema9 = fechamento.ewm(span=9, adjust=False, min_periods=9).mean()
    ema21 = fechamento.ewm(span=21, adjust=False, min_periods=21).mean()
    anterior = fechamento.shift()
    tr = pd.concat([(m15["maxima"] - m15["minima"]), (m15["maxima"] - anterior).abs(),
                    (m15["minima"] - anterior).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14, min_periods=14).mean()
    janela_atr = atr.dropna().tail(48)
    if len(janela_atr) < 8 or pd.isna(ema21.iloc[-1]) or pd.isna(atr.iloc[-1]):
        return {"direcao": 0, "motivo": "M15 sem histórico suficiente para regime"}
    percentil = float(janela_atr.rank(pct=True).iloc[-1])
    if not 0.15 <= percentil <= 0.85:
        return {"direcao": 0, "motivo": "volatilidade M15 fora da faixa intermediária", "atr_percentil": percentil}
    alta = fechamento.iloc[-1] > ema21.iloc[-1] and ema9.iloc[-1] > ema21.iloc[-1] and ema21.iloc[-1] > ema21.iloc[-2]
    baixa = fechamento.iloc[-1] < ema21.iloc[-1] and ema9.iloc[-1] < ema21.iloc[-1] and ema21.iloc[-1] < ema21.iloc[-2]
    direcao = 1 if alta else -1 if baixa else 0
    return {"direcao": direcao, "motivo": "" if direcao else "M15 sem tendência alinhada", "atr_percentil": percentil}


def consenso_usd_m15(velas_por_par: dict[str, pd.DataFrame], entrada: pd.Timestamp) -> dict:
    """Força relativa do USD nos três pares, usando três M15 já fechadas.

    EURUSD e GBPUSD caindo favorecem USD; USDJPY subindo favorece USD. Dois
    votos são o mínimo para formar consenso; um par sozinho fica neutro.
    """
    votos: list[int] = []
    for ativo in sorted(PARES):
        m15 = _m15_fechadas(velas_por_par.get(ativo, pd.DataFrame()), entrada)
        if len(m15) < 4:
            continue
        retorno = float(m15["fechamento"].iloc[-1] / m15["fechamento"].iloc[-4] - 1)
        if retorno == 0:
            continue
        lado_par = 1 if retorno > 0 else -1
        votos.append(lado_par if ativo == "USDJPY" else -lado_par)
    alta, baixa = votos.count(1), votos.count(-1)
    direcao = "USD alta" if alta >= 2 and alta > baixa else "USD baixa" if baixa >= 2 and baixa > alta else "neutra"
    return {"direcao_usd": direcao, "votos": max(alta, baixa), "pares": len(votos)}


def avaliar_tendencia_h1(h1: pd.DataFrame, entrada: pd.Timestamp, ema_periodo: int = 50) -> dict:
    """Calcula a EMA em candles H1 nativos, fechados e recebidos até a entrada."""
    if ema_periodo != 50:
        raise ValueError("O teste corrente deve manter EMA 50 fixa.")
    if h1.empty:
        return {"tendencia": "indisponivel", "motivo": "Candles H1 ainda não disponíveis"}
    instante = pd.Timestamp(entrada)
    v = h1.copy().sort_index()
    duracao = pd.Timedelta(hours=1)
    v = v[(v.index + duracao <= instante) & (v["recebido_em"].isna() | (v["recebido_em"] <= instante))]
    if "origem" in v and not v.empty:
        v = v[v["origem"].fillna("").str.startswith("yahoo:1h")]
    if len(v) < ema_periodo:
        return {"tendencia": "indisponivel", "motivo": f"EMA H1 50 exige 50 candles disponíveis; há {len(v)}"}
    ema = v["fechamento"].astype(float).ewm(span=ema_periodo, adjust=False, min_periods=ema_periodo).mean()
    preco, atual = float(v["fechamento"].iloc[-1]), float(ema.iloc[-1])
    anterior = float(ema.iloc[-2]) if len(ema) > 1 else math.nan
    pct = (preco / atual - 1) * 100 if atual else math.nan
    inclinacao = (atual / anterior - 1) * 100 if anterior else math.nan
    tendencia = "alta" if preco > atual else "baixa" if preco < atual else "neutra"
    return {"tendencia": tendencia, "motivo": "" if tendencia != "neutra" else "Preço igual à EMA H1",
            "fechamento": preco, "ema": atual, "preco_vs_ema_pct": pct, "inclinacao_ema_pct": inclinacao,
            "candle_h1": v.index[-1].isoformat(), "recebido_em": str(v["recebido_em"].iloc[-1])}


def _direcao_label(direcao: int) -> str:
    return "Compra" if direcao == 1 else "Venda"


def _indicadores_json(indicadores: dict) -> str:
    limpos = {}
    for chave, valor in indicadores.items():
        try:
            nulo = valor is None or bool(pd.isna(valor))
        except (TypeError, ValueError):
            nulo = valor is None
        if nulo or (isinstance(valor, float) and not math.isfinite(valor)):
            limpos[str(chave)] = None
        elif hasattr(valor, "item"):
            limpos[str(chave)] = valor.item()
        else:
            limpos[str(chave)] = valor
    return json.dumps(limpos, ensure_ascii=False, default=str, sort_keys=True)


def _numero(valor) -> str:
    if valor is None or pd.isna(valor):
        return ""
    return f"{float(valor):.8f}".rstrip("0").rstrip(".").replace(".", ",")


def _brt(valor: str | None) -> str:
    if not valor:
        return ""
    return pd.Timestamp(valor).tz_convert(BRASILIA).strftime("%Y-%m-%d %H:%M:%S")


class CarteirasSombraForex:
    """Compara baseline, H1 e um desafiante de regime, sem enviar ordens."""

    def __init__(self, diario, velas_h1, limite_exposicao_usd: int = 1, velas_m1=None):
        if limite_exposicao_usd < 1:
            raise ValueError("O limite de exposição USD deve ser pelo menos 1.")
        self.diario = diario
        self.velas_h1 = velas_h1
        self.velas_m1 = velas_m1
        self.limite_exposicao_usd = limite_exposicao_usd
        diario.con.execute("""CREATE TABLE IF NOT EXISTS sinais_forex_sombra (
            chave TEXT NOT NULL, carteira TEXT NOT NULL, ativo TEXT NOT NULL, timeframe INTEGER NOT NULL,
            modalidade TEXT NOT NULL, direcao INTEGER NOT NULL, direcao_usd TEXT NOT NULL,
            entrada_em TEXT NOT NULL, expira_em TEXT NOT NULL, payout REAL NOT NULL,
            tendencia_h1 TEXT NOT NULL, preco_vs_ema_pct REAL, inclinacao_ema_pct REAL,
            indicadores TEXT NOT NULL, exposicao_usd INTEGER NOT NULL, inverteu_60m INTEGER NOT NULL,
            filtro TEXT NOT NULL, motivo_bloqueio TEXT NOT NULL DEFAULT '', situacao TEXT NOT NULL DEFAULT 'aberta',
            resultado TEXT, pnl REAL, preco_entrada REAL, preco_saida REAL, motivo_saida TEXT, encerrado_em TEXT,
            PRIMARY KEY (chave, carteira))""")
        diario.con.execute("CREATE INDEX IF NOT EXISTS sombra_forex_abertas ON sinais_forex_sombra (situacao, ativo, entrada_em)")
        diario.con.commit()

    def registrar(self, *, sinal: dict, direcao: int, indicadores: dict, vetos_calendario: tuple[str, ...] = ()) -> None:
        ativo = str(sinal["ativo"])
        if ativo not in PARES or sinal.get("candle") != 5 or sinal.get("expiracao_min") != 5:
            return
        entrada = pd.Timestamp(sinal["entrada_em"])
        expira = pd.Timestamp(sinal["expira_em"])
        usd = classificar_dolar(ativo, direcao)
        h1 = self.velas_h1.ler(ativo, como_de=entrada.to_pydatetime())
        leitura = avaliar_tendencia_h1(h1, entrada)
        sinal_h1 = 1 if leitura["tendencia"] == "alta" else -1 if leitura["tendencia"] == "baixa" else 0
        anteriores = self.diario.con.execute(
            "SELECT direcao, entrada_em FROM sinais_forex_sombra WHERE carteira = 'sombra_atual' AND ativo = ? AND entrada_em < ? ORDER BY entrada_em DESC LIMIT 1",
            (ativo, entrada.isoformat())).fetchone()
        inverteu = bool(anteriores and int(anteriores["direcao"]) != direcao
                        and entrada - pd.Timestamp(anteriores["entrada_em"]) < pd.Timedelta(minutes=60))
        aberta = self.diario.con.execute(
            "SELECT COUNT(*) FROM sinais_forex_sombra WHERE carteira = 'sombra_filtro' AND filtro = 'executada' AND direcao_usd = ? AND entrada_em <= ? AND expira_em > ?",
            (usd, entrada.isoformat(), entrada.isoformat())).fetchone()[0]
        motivo = ""
        if sinal_h1 == 0:
            motivo = leitura.get("motivo", "Tendência H1 indisponível")
        elif direcao != sinal_h1:
            motivo = "Sinal contra a tendência H1"
        elif aberta >= self.limite_exposicao_usd:
            motivo = "Limite de exposição na mesma direção do USD"
        filtro = "bloqueada" if motivo else "executada"
        motivo_regime = " | ".join(str(veto) for veto in vetos_calendario if str(veto).strip()) or motivo
        if not motivo_regime and self.velas_m1 is None:
            motivo_regime = "velas M1 indisponíveis para o desafiante"
        pares_m1 = {}
        if not motivo_regime:
            try:
                pares_m1 = {par: self.velas_m1.ler(par, como_de=entrada.to_pydatetime()) for par in PARES}
                regime = avaliar_regime_m15(pares_m1[ativo], entrada)
                consenso = consenso_usd_m15(pares_m1, entrada)
            except (OSError, ValueError, KeyError):
                motivo_regime = "dados M1 indisponíveis para o desafiante"
            else:
                if int(regime["direcao"]) != direcao:
                    motivo_regime = str(regime["motivo"] or "M15 não confirma a direção")
                elif consenso["direcao_usd"] != usd:
                    motivo_regime = f"consenso M15: {consenso['direcao_usd']} ({consenso['votos']}/{consenso['pares']})"
        if not motivo_regime:
            aberta_regime = self.diario.con.execute(
                "SELECT COUNT(*) FROM sinais_forex_sombra WHERE carteira = 'sombra_regime_consenso' AND filtro = 'executada' AND direcao_usd = ? AND entrada_em <= ? AND expira_em > ?",
                (usd, entrada.isoformat(), entrada.isoformat())).fetchone()[0]
            if aberta_regime >= self.limite_exposicao_usd:
                motivo_regime = "Limite de exposição na mesma direção do USD"
        filtro_regime = "bloqueada" if motivo_regime else "executada"
        indicadores_entrada = {**indicadores, "H1 candle utilizado": leitura.get("candle_h1"),
                               "H1 recebido em": leitura.get("recebido_em"), "Fechamento H1": leitura.get("fechamento"),
                               "EMA H1": leitura.get("ema")}
        comuns = (sinal["chave"], ativo, int(sinal["candle"]), direcao, usd, entrada.isoformat(), expira.isoformat(),
                  float(sinal["payout"]), leitura["tendencia"], leitura.get("preco_vs_ema_pct"),
                  leitura.get("inclinacao_ema_pct"), _indicadores_json(indicadores_entrada),
                  int(aberta), int(inverteu))
        for carteira, estado_filtro, razao in (("sombra_atual", "executada", ""), ("sombra_filtro", filtro, motivo),
                                                ("sombra_regime_consenso", filtro_regime, motivo_regime)):
            self.diario.con.execute("""INSERT OR IGNORE INTO sinais_forex_sombra
                (chave, carteira, ativo, timeframe, modalidade, direcao, direcao_usd, entrada_em, expira_em, payout,
                 tendencia_h1, preco_vs_ema_pct, inclinacao_ema_pct, indicadores, exposicao_usd, inverteu_60m, filtro, motivo_bloqueio)
                VALUES (?, ?, ?, ?, 'expiracao_fixa', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (comuns[0], carteira, comuns[1], comuns[2], *comuns[3:], estado_filtro, razao))
        self.diario.con.commit()

    def abertas(self) -> list:
        return self.diario.con.execute("SELECT * FROM sinais_forex_sombra WHERE situacao = 'aberta' ORDER BY entrada_em, chave, carteira").fetchall()

    def encerrar(self, chave: str, apurado: dict, agora: pd.Timestamp) -> None:
        self.diario.con.execute("""UPDATE sinais_forex_sombra SET situacao = 'encerrada', resultado = ?, pnl = ?,
            preco_entrada = ?, preco_saida = ?, motivo_saida = ?, encerrado_em = ? WHERE chave = ? AND situacao = 'aberta'""",
            (apurado["resultado"], apurado["pnl"], apurado["preco_entrada"], apurado["preco_saida"],
             apurado["encerrado_por"], agora.isoformat(), chave))
        self.diario.con.commit()

    def exportar_csv(self, destino: Path | str) -> Path:
        destino = Path(destino)
        destino.parent.mkdir(parents=True, exist_ok=True)
        linhas = self.diario.con.execute("SELECT * FROM sinais_forex_sombra ORDER BY entrada_em, carteira").fetchall()
        temporario = destino.with_suffix(destino.suffix + ".tmp")
        with temporario.open("w", newline="", encoding="utf-8") as arquivo:
            escritor = csv.writer(arquivo, delimiter=";", lineterminator="\n")
            escritor.writerow(CABECALHO)
            for l in linhas:
                escritor.writerow([
                    _brt(l["entrada_em"]), _brt(l["encerrado_em"]), l["ativo"], f"M{l['timeframe']}", l["modalidade"], l["carteira"],
                    _direcao_label(l["direcao"]), l["resultado"] or "aberta", _numero(l["pnl"]), _numero(l["preco_entrada"]),
                    _numero(l["preco_saida"]), l["motivo_saida"] or "", int((pd.Timestamp(l["expira_em"]) - pd.Timestamp(l["entrada_em"])).total_seconds() / 60),
                    l["direcao_usd"], l["tendencia_h1"], _numero(l["preco_vs_ema_pct"]), _numero(l["inclinacao_ema_pct"]),
                    l["indicadores"], l["exposicao_usd"], "sim" if l["inverteu_60m"] else "não", l["filtro"], l["motivo_bloqueio"],
                ])
        temporario.replace(destino)
        return destino

    def apurar(self, velas_m1, agora: pd.Timestamp, ativo: str | None = None) -> int:
        apuradas = 0
        unicas = {l["chave"]: l for l in self.abertas() if l["carteira"] == "sombra_atual" and (ativo is None or l["ativo"] == ativo)}
        for chave, l in unicas.items():
            entrada, vence = pd.Timestamp(l["entrada_em"]), pd.Timestamp(l["expira_em"])
            if vence > agora:
                continue
            resultado = liquidar_fixa(velas_m1, entrada, int((vence - entrada).total_seconds() / 60), int(l["direcao"]), float(l["payout"]))
            if resultado:
                self.encerrar(chave, resultado, agora)
                apuradas += 1
            elif agora - vence > pd.Timedelta(days=1):
                self.diario.con.execute("UPDATE sinais_forex_sombra SET situacao = 'sem_preco', resultado = 'sem_preco', encerrado_em = ? WHERE chave = ? AND situacao = 'aberta'",
                                         (agora.isoformat(), chave))
                self.diario.con.commit()
                apuradas += 1
        return apuradas


def _pnl(valor: str) -> float:
    return float(str(valor).replace(".", "").replace(",", ".")) if "," in str(valor) else float(valor)


def _normalizar_resultado(valor: str) -> str:
    v = str(valor).strip().casefold()
    return {"ganho": "ganho", "win": "ganho", "vitória": "ganho", "perda": "perda", "loss": "perda",
            "empate": "empate", "draw": "empate"}.get(v, v)


def _metricas(registros: list[dict]) -> dict:
    validas = [r for r in registros if _normalizar_resultado(r.get("Resultado", "")) in {"ganho", "perda", "empate"}]
    ganhos = sum(_normalizar_resultado(r["Resultado"]) == "ganho" for r in validas)
    perdas = sum(_normalizar_resultado(r["Resultado"]) == "perda" for r in validas)
    empates = sum(_normalizar_resultado(r["Resultado"]) == "empate" for r in validas)
    decididas = ganhos + perdas
    pnl = [_pnl(r.get("P&L simulado", "0") or "0") for r in validas]
    curva = pico = drawdown = 0.0
    for valor in pnl:
        curva += valor
        pico = max(pico, curva)
        drawdown = max(drawdown, pico - curva)
    if decididas:
        inferior = 0.0 if ganhos == 0 else float(beta.ppf(ALFA / 2, ganhos, decididas - ganhos + 1))
        superior = 1.0 if ganhos == decididas else float(beta.ppf(1 - ALFA / 2, ganhos + 1, decididas - ganhos))
        pvalor = float(binomtest(ganhos, decididas, P0, alternative="greater").pvalue)
    else:
        inferior = superior = pvalor = None
    return {"operacoes": len(validas), "ganhos": ganhos, "perdas": perdas, "empates": empates,
            "pendentes": sum(_normalizar_resultado(r.get("Resultado", "")) == "aberta" for r in registros),
            "sem_preco": sum(_normalizar_resultado(r.get("Resultado", "")) == "sem_preco" for r in registros),
            "bloqueadas": sum(str(r.get("Filtro", "")).casefold() == "bloqueada" for r in registros),
            "acerto_sem_empates": ganhos / decididas if decididas else None, "pnl_total": sum(pnl),
            "pnl_medio_por_operacao": sum(pnl) / len(validas) if validas else None, "drawdown_maximo": drawdown,
            "ic95_exato_acerto": [inferior, superior] if decididas else None, "p_binomial_maior_que_54_05": pvalor}


def relatorio_csv(caminho: Path | str) -> dict:
    with Path(caminho).open("r", newline="", encoding="utf-8-sig") as f:
        registros = list(csv.DictReader(f, delimiter=";"))
    registros.sort(key=lambda r: r.get("Entrada BRT", ""))
    carteiras: dict[str, list[dict]] = {}
    for r in registros:
        carteira = r.get("Carteira", "").strip()
        if carteira == "sombra":
            carteira = "sombra_atual"
        if carteira not in {"sombra_atual", "sombra_filtro", "sombra_regime_consenso"}:
            continue
        carteiras.setdefault(carteira, []).append(r)
    saida = {"carteiras": {}, "aviso_nao_conclusivo": False}
    for carteira in ("sombra_atual", "sombra_filtro", "sombra_regime_consenso"):
        todas = carteiras.get(carteira, [])
        bloqueadas = sum(str(r.get("Filtro", "")).casefold() == "bloqueada" for r in todas)
        linhas = [r for r in todas if str(r.get("Filtro", "executada")).casefold() != "bloqueada"]
        saida["carteiras"][carteira] = _metricas(linhas)
        saida["carteiras"][carteira]["bloqueadas"] = bloqueadas
        saida["aviso_nao_conclusivo"] |= saida["carteiras"][carteira]["operacoes"] < 500
        for dimensao, coluna in (("por_paridade", "Paridade"), ("por_direcao", "Direção"), ("por_direcao_usd", "Direção USD")):
            grupos: dict[str, list[dict]] = {}
            for r in linhas:
                grupos.setdefault(r.get(coluna, ""), []).append(r)
            saida["carteiras"][carteira][dimensao] = {k: _metricas(v) for k, v in grupos.items()}
    saida["ponto_equilibrio"] = P0
    saida["aviso"] = "Resultados ainda não conclusivos: cada carteira precisa de pelo menos 500 operações encerradas." if saida["aviso_nao_conclusivo"] else ""
    return saida


def main() -> None:
    parser = argparse.ArgumentParser(description="Relatório estatístico das carteiras sombra Forex a partir do CSV.")
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    print(json.dumps(relatorio_csv(args.csv), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
