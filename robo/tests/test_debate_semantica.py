"""Estudo D1: o que a ferramenta detectou, o significado técnico, a interpretação da IA e a decisão são camadas separadas."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estudos" / "tese"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from debate import dados as dd  # noqa: E402
from debate import debate as db  # noqa: E402
from debate import dossie as ds  # noqa: E402
from debate import semantica as se  # noqa: E402
from test_debate_dossie import FIM, passeio  # noqa: E402
from test_debate_fluxo import Falsa, dossie, juizo, lado  # noqa: E402

SEM = "sem direção"


def grafico(*finais, antes=0.0, base=80):
    """Velas de 15 min em vaivém entre 99 e 101, um trecho com inclinação `antes` por vela e as velas `finais` (abertura, máxima, mínima, fechamento)."""
    c = list(100 + np.sin(np.arange(base) * 2 * np.pi / 16))
    c += [c[-1] + antes * (i + 1) for i in range(6)] if antes else []
    o = [c[0]] + c[:-1]
    linhas = [(a, max(a, f) + 0.05, min(a, f) - 0.05, f) for a, f in zip(o, c)] + list(finais)
    v = pd.DataFrame(linhas, columns=["abertura", "maxima", "minima", "fechamento"], index=pd.date_range("2025-04-01", periods=len(linhas), freq="15min", tz="UTC"))
    return v.assign(volume=10.0, volume_cotacao=1000.0, volume_comprador=5.0, negocios=10.0)


def achar(v, tecnica):
    return [x for x in se.detectar(v, "15min") if x["tecnica"] == tecnica]


def ultimo(v):
    return float(v["fechamento"].iloc[-1])


def test_varredura_de_topo_e_baixa_e_a_de_fundo_e_alta():
    (t,) = achar(grafico((100.0, 101.6, 99.9, 100.2)), "varredura_topo")
    (f,) = achar(grafico((100.0, 100.1, 98.4, 99.8)), "varredura_fundo")
    assert t["direcao"] == "baixa" and f["direcao"] == "alta"


def test_varredura_anulada_por_fechamento_alem_do_nivel_perde_a_direcao():
    (t,) = achar(grafico((100.0, 101.6, 99.9, 100.2), (100.2, 102.6, 100.1, 102.5)), "varredura_topo")
    assert t["direcao"] == SEM and "anulada" in t["detectou"]


def test_engolfo_mantem_o_proprio_lado():
    assert achar(grafico((100.0, 100.5, 99.95, 100.4), (100.5, 100.6, 99.7, 99.8)), "engolfo_baixa")[0]["direcao"] == "baixa"
    assert achar(grafico((100.0, 100.05, 99.5, 99.6), (99.5, 100.3, 99.4, 100.2)), "engolfo_alta")[0]["direcao"] == "alta"


@pytest.mark.parametrize("antes, direcao", [(-0.5, "alta"), (0.5, "baixa"), (0.0, SEM)])
def test_martelo_depende_do_movimento_anterior(antes, direcao):
    v = grafico(antes=antes)
    p = ultimo(v)
    v = pd.concat([v, grafico((p, p + 0.02, p - 1.0, p + 0.01)).iloc[-1:].set_axis([v.index[-1] + pd.Timedelta("15min")])])
    (m,) = achar(v, "martelo")
    assert m["direcao"] == direcao


def test_falso_rompimento_inverte_o_lado_do_rompimento():
    (b,) = achar(grafico((100.0, 102.1, 99.9, 102.0), (102.0, 102.1, 99.9, 100.0)), "falso_rompimento_alta")
    assert b["direcao"] == "baixa"
    (r,) = achar(grafico((100.0, 102.1, 99.9, 102.0)), "rompimento_alta")
    assert r["direcao"] == "alta"


def test_sem_direcao_propria():
    v = passeio(3).pipe(lambda x: x[x.index < FIM])
    from mneme import indicadores as ind
    from mneme.desenho import desenhar
    achados = [x for t in ("1h", "15min") for x in se.detectar(ind.reamostrar(v, t), t, desenhar(v, "", t))]
    neutras = {x["tecnica"] for x in achados if x["tecnica"] in se.NUNCA_TEM_DIRECAO}
    assert {"fibonacci", "adx", "rsi", "volume"} <= neutras
    assert all(x["direcao"] == SEM for x in achados if x["tecnica"] in se.NUNCA_TEM_DIRECAO)


def test_fibonacci_diz_a_perna_e_quando_deixa_de_valer():
    sobe = {str(n): 110 - n * 10 for n in (0.236, 0.382, 0.5, 0.618, 0.786)}
    x = se.ler_fibonacci(sobe, 105.0, 1.0)
    assert "perna de alta de 100 a 110" in x["detectou"] and "50%" in x["detectou"] and x["valida"]
    assert not se.ler_fibonacci(sobe, 99.0, 1.0)["valida"]  # devolveu tudo
    alem = se.ler_fibonacci(sobe, 112.0, 1.0)
    assert not alem["valida"] and "além do fim" in alem["detectou"] and "devolveu" not in alem["detectou"]
    assert not se.ler_fibonacci(sobe, 105.0, 5.0)["valida"]  # perna de 2 ATR


@pytest.mark.parametrize("tipo, toques, preco, direcao", [("LTA", 3, 101.0, "alta"), ("LTA", 2, 101.0, SEM), ("LTA", 3, 99.8, SEM), ("LTB", 3, 99.0, "baixa"), ("LTB", 4, 100.3, SEM), ("LTB", 5, 93.0, SEM)])
def test_linha_de_tendencia_so_tem_lado_confirmada_e_respeitada(tipo, toques, preco, direcao):
    assert se.ler_linha(tipo, toques, 100.0, preco, 1.0)["direcao"] == direcao


def test_toda_tecnica_tem_significado_validade_e_limite():
    for nome, g in se.GLOSSARIO.items():
        assert g["significado"] and g["vale"] and g["limite"], nome
    for baixa in ("varredura_topo", "engolfo_baixa", "falso_rompimento_alta", "rompimento_baixa"):
        assert "baixa" in se.GLOSSARIO[baixa]["significado"]


@pytest.fixture(scope="module")
def d():
    v = passeio()
    oi = pd.Series(np.linspace(1000, 1100, len(v.index[::5])), index=v.index[::5])
    return ds.montar("BTCUSDT", FIM, dd.cortar(v, oi, pd.Series(1e-4, index=v.index[::480]), FIM))


def test_dossie_separa_deteccao_de_significado(d):
    assert d.texto.index("DETECÇÕES") < d.texto.index("GLOSSÁRIO") < d.texto.index("NÍVEIS")
    usadas = {x["tecnica"] for x in d.deteccoes}
    assert {"fibonacci"} <= usadas and set(d.glossario) >= usadas
    for x in d.deteccoes:
        assert f"{x['id']} [{x['direcao']}]" in d.texto and d.direcoes[x["id"]] == x["direcao"]
    assert len(d.texto) < 8_500  # cabe no contexto junto com as falas e o raciocínio
    assert not any(x["direcao"] == SEM for x in d.deteccoes if x["tecnica"] in ("tendencia", "estrutura", "macd"))  # ausência de sinal fica nos FATOS
    assert "sinais de alta: E" in d.texto and " de alta, " not in d.texto.split("FATOS")[1].split("NÍVEIS")[0]  # ids, sem placar para contar votos
    assert "Fibonacci M15" in d.texto or "M15: Fibonacci" in d.texto


# ---------- interpretação e decisão ----------

D = dict(ids=["E1", "E2", "E3"], evidencias={"E1": "engolfo de alta", "E2": "varredura de topo", "E3": "Fibonacci"}, direcoes={"E1": "alta", "E2": "baixa", "E3": SEM})


def lido(*pares):
    return [{"evidencia": e, "sentido": s, "leitura": "x"} for e, s in pares]


def test_sentido_trocado_e_erro_de_interpretacao():
    c = db.conferir(juizo(interpretacao=lido(("E2", "alta"))), dossie(**D), ["L1"])
    assert "E2" in c["erro_leitura"] and c["direcao_1h"] == SEM and c["decisao"] == "Aguardar"


def test_dar_direcao_ao_que_nao_tem_e_aviso():
    c = db.conferir(juizo(interpretacao=lido(("E1", "alta"), ("E3", "alta")), gatilho={"evidencias": ["E1"], "texto": ""}), dossie(**D), ["L1"])
    assert not c["erro_leitura"] and any("E3" in a for a in c["avisos"]) and c["decisao"] == "Long"


def test_gatilho_so_com_sinal_contrario_nao_abre_operacao():
    c = db.conferir(juizo(gatilho={"evidencias": ["E2"], "texto": ""}), dossie(**D), ["L1"])
    assert c["erro_operacao"] and c["direcao_1h"] == "alta" and c["decisao"] == "Aguardar"


def test_argumento_invertido_nao_chega_ao_juiz_e_fica_registrado():
    ruim = lado()
    ruim["argumentos"] = [{"bloco": "agora", "evidencias": ["E2"], "texto": "varredura de topo indica alta"}, {"bloco": "agora", "evidencias": ["E1"], "texto": "engolfo bom"}]
    f = Falsa(ruim, lado("S1"), juizo(gatilho={"evidencias": ["E1"], "texto": ""}))
    r = db.braco_debate(dossie(**D), f.cliente)
    assert "indica alta" not in f.pedidos[2]["messages"][1]["content"] and "engolfo bom" in f.pedidos[2]["messages"][1]["content"]
    assert [a["evidencias"] for a in r["bull"]["invertidos"]] == [["E2"]]


def test_os_dois_bracos_respondem_a_mesma_interpretacao():
    f = Falsa(juizo(interpretacao=lido(("E1", "alta")), gatilho={"evidencias": ["E1"], "texto": ""}))
    db.braco_unico(dossie(**D), f.cliente)
    campos = list(f.pedidos[0]["format"]["properties"])
    assert campos[0] == "interpretacao" and campos.index("direcao_1h") < campos.index("decisao")
