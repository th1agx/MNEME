"""D1, terceira versão: sinais completos, contrárias respondidas, invalidação objetiva e confiança apoiada."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estudos" / "tese"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from debate import dados as dd  # noqa: E402
from debate_v3 import juizo as jz  # noqa: E402
from debate_v3 import medir as md  # noqa: E402
from debate_v3 import rodar as rd  # noqa: E402
from debate_v3 import sinais as sn  # noqa: E402
from debate_v3.banco import Banco  # noqa: E402
from test_debate_dossie import FIM, passeio  # noqa: E402
from test_debate_fluxo import T0, Falsa, lado  # noqa: E402


def sinal(i, tempo, tecnica, direcao):
    return {"id": i, "tempo": tempo, "tecnica": tecnica, "direcao": direcao, "forca": sn.forca(tecnica, tempo), "preco": 100.0, "referencia": "fechamento",
            "anula": "x", "significado": "y", "detectou": tecnica, "bloco": "contexto" if tempo in ("H4", "H1") else "agora", "familia": sn.familia(tecnica)}


SINAIS = [sinal("E1", "H1", "tendencia", "alta"), sinal("E2", "M15", "estrutura", "alta"), sinal("E3", "M15", "varredura_topo", "baixa"), sinal("E4", "M5", "macd", "baixa")]
LONGO = {"id": "L1", "lado": 1, "tipo": "mercado", "entrada": 100.0, "stop": 99.0, "alvo": 102.0, "rr": 1.6, "custo_r": 0.14, "obstaculos": 0, "invalida": ["C1"]}
CURTO = {"id": "S1", "lado": -1, "tipo": "recuo", "entrada": 101.0, "stop": 102.0, "alvo": 99.0, "rr": 1.6, "custo_r": 0.14, "obstaculos": 0, "invalida": ["C2"]}
COND = [{"id": "C1", "tipo": "fechamento", "tempo": "M15", "nivel": "N1", "limite": 99.5, "valor": 100.0, "sentido": "baixa", "texto": "M15 fechar abaixo de N1 (99.5)"},
        {"id": "C2", "tipo": "fechamento", "tempo": "M15", "nivel": "N2", "limite": 101.5, "valor": 100.0, "sentido": "alta", "texto": "M15 fechar acima de N2 (101.5)"},
        {"id": "C3", "tipo": "macd", "tempo": "M15", "nivel": "", "limite": 0.0, "valor": 0.2, "sentido": "baixa", "texto": "MACD de M15 cruzar para baixo do sinal"}]


def dossie(**troca):
    base = dict(ativo="BTCUSDT", momento=T0.isoformat(), preco=100.0, atr_h1=1.0, atr_m15=0.5, texto="dossiê", ids=["E1", "E2", "E3", "E4", "E5"], evidencias={f"E{i}": "x" for i in range(1, 6)},
                direcoes={s["id"]: s["direcao"] for s in SINAIS} | {"E5": "sem direção"}, estados={"H4": "alta", "H1": "alta", "M15": "lateral", "M5": "alta"}, niveis=[], planos=[LONGO, CURTO],
                fontes={}, m5_fechou=1, sinais=SINAIS, condicoes=COND, versao=3)
    return sn.Dossie3(**(base | troca))


def contra(i="E3", **troca):
    return {"evidencia": i, "sentido": "baixa", "porque": "a varredura não rompeu a estrutura de alta", "responde_com": ["E1"], "efeito": "pesa menos"} | troca


def resposta(**troca):
    base = {"contexto": {"direcao": "alta", "evidencias": ["E1"], "texto": "x"}, "direcao_1h": "alta",
            "favoraveis": [{"evidencia": "E1", "sentido": "alta", "leitura": "tendência firme"}], "contrarias": [contra()],
            "gatilho": {"evidencias": ["E2"], "texto": "x"}, "confianca": 60, "confianca_porque": "x", "decisao": "Long L1", "horizonte": 4, "motivo_espera": "nenhum",
            "invalidacao": ["C1"], "tese": "x"}
    return base | troca


# ---------- tabela de sinais e condições ----------

@pytest.fixture(scope="module")
def real():
    v = passeio()
    oi = pd.Series(np.linspace(1000, 1100, len(v.index[::5])), index=v.index[::5])
    f = pd.Series(1e-4, index=v.index[::480])
    return v, oi, f


def montar(bruto):
    return sn.montar("BTCUSDT", FIM, dd.cortar(*bruto, FIM))


def test_todo_sinal_com_direcao_esta_na_tabela_com_preco_e_significado(real):
    d = montar(real)
    assert {s["id"] for s in d.sinais} == {i for i, x in d.direcoes.items() if x != "sem direção"} and d.sinais
    for s in d.sinais:
        assert s["preco"] > 0 and s["anula"] and s["significado"] and s["referencia"] and s["forca"] in (1, 2, 3)
        assert f"{s['id']} | " in d.texto
    assert all(i in d.texto for i in d.ids) and "<" not in d.texto


def test_condicoes_ainda_nao_aconteceram_e_o_futuro_nao_muda_nada(real):
    d = montar(real)
    assert d.condicoes and not any(sn.aconteceu(c) for c in d.condicoes)
    for p in d.planos:
        cs = [c for c in d.condicoes if c["id"] in p["invalida"]]
        assert cs and all(min(p["entrada"], p["stop"]) < c["limite"] < max(p["entrada"], p["stop"]) and c["sentido"] == ("baixa" if p["lado"] > 0 else "alta") for c in cs)
    v, oi, f = (x.copy() for x in real)
    v.loc[v.index >= FIM] *= 3
    assert montar((v, oi, f)) == d


def test_sinal_ja_anulado_pelo_proprio_preco_perde_o_lado(real, monkeypatch):
    original = sn._referencia
    monkeypatch.setattr(sn, "_referencia", lambda x, v, a: (float(v["fechamento"].iloc[-1]) * (1.01 if x["direcao"] == "alta" else 0.99), "último fundo", "x", True) if x["tecnica"] == "estrutura" else original(x, v, a))
    d = montar(real)
    anuladas = [x for x in d.deteccoes if "já anulado" in x["detectou"]]
    assert anuladas and all(x["direcao"] == "sem direção" and d.direcoes[x["id"]] == "sem direção" for x in anuladas)
    assert not {x["id"] for x in anuladas} & {s["id"] for s in d.sinais}
    fatos = next(l for l in d.texto.splitlines() if l.startswith("sinais de alta:"))
    assert not any(f"{x['id']}," in fatos + "," or f"{x['id']};" in fatos for x in anuladas)


def test_condicao_ja_acontecida_e_reconhecida():
    assert not sn.aconteceu(COND[0]) and sn.aconteceu(COND[0] | {"valor": 99.4}) and sn.aconteceu(COND[1] | {"valor": 101.6})


def test_forca_cai_um_degrau_em_m5():
    assert [sn.forca("varredura_topo", t) for t in ("M15", "M5")] == [3, 2] and [sn.forca("macd", t) for t in ("H1", "M5")] == [1, 1]
    assert sn.forca("estrutura", "H4") == 2


def test_contrarias_principais_por_forca_e_tempo():
    s = [sinal("E1", "H4", "engolfo_baixa", "baixa"), sinal("E2", "M5", "varredura_topo", "baixa"), sinal("E3", "M15", "estrutura", "baixa"), sinal("E4", "H1", "ltb", "baixa"), sinal("E5", "", "agressao", "baixa")]
    assert [x["id"] for x in sn.contrarias_principais(s, "alta")] == ["E4", "E3", "E1"]
    assert [x["id"] for x in sn.contrarias_principais(s[4:], "alta")] == ["E5"] and sn.contrarias_principais(s, "baixa") == []


def test_qualidade_agrupa_sinais_parecidos():
    base = [sinal("E1", "H1", "tendencia", "alta"), sinal("E2", "H4", "estrutura", "alta"), sinal("E3", "H1", "macd", "alta")]
    assert sn.qualidade(base, "alta")["saldo"] == 1 and sn.qualidade(base, "alta")["maximo"] == 70  # três sinais, um grupo
    clara = base + [sinal("E4", "M15", "estrutura", "alta"), sinal("E5", "M15", "varredura_fundo", "alta"), sinal("E6", "", "agressao", "alta")]
    assert sn.qualidade(clara, "alta") == {"saldo": 4, "nome": "muito clara", "maximo": 85}
    com_forte_contra = clara + [sinal("E7", "M15", "ltb", "baixa"), sinal("E8", "M15", "engolfo_alta", "alta")]
    assert sn.qualidade(com_forte_contra, "alta") == {"saldo": 3, "nome": "clara", "maximo": 80}
    assert sn.qualidade(clara, "baixa")["maximo"] == 60 and sn.qualidade(clara, "sem direção")["maximo"] == 50
    so_agora = [x for x in clara if x["bloco"] == "agora"]
    assert sn.qualidade(so_agora, "alta")["nome"] == "leve"


# ---------- conferência ----------

def conferir(**troca):
    return jz.conferir(resposta(**troca), dossie(), ["L1", "S1"])


def test_entrada_completa_passa():
    c = conferir()
    assert c["decisao"] == "Long" and c["plano"]["id"] == "L1" and not c["erro_leitura"] and not c["erro_operacao"]


@pytest.mark.parametrize("troca, pedaco", [
    ({"contrarias": []}, "E3"),
    ({"contrarias": [contra(efeito=jz.AGUARDAR)]}, "forte o bastante"),
    ({"contrarias": [contra(porque="ok")]}, "explic"),
    ({"contrarias": [contra(responde_com=[])]}, "responde"),
    ({"contrarias": [contra(responde_com=["E4"])]}, "responde"),
    ({"invalidacao": ["C3"]}, "invalida"),
    ({"invalidacao": ["C1", "C2"]}, "C2"),
    ({"invalidacao": []}, "invalida"),
    ({"decisao": "Long S1"}, "plano"),
    ({"decisao": "Long"}, "plano"),
    ({"decisao": "Short S1"}, "direção"),
    ({"direcao_1h": "sem direção"}, "direção"),
    ({"favoraveis": []}, "favorável"),
    ({"gatilho": {"evidencias": ["E3"], "texto": "x"}}, "gatilho"),
])
def test_entrada_incompleta_vira_aguardar(troca, pedaco):
    c = conferir(**troca)
    assert c["decisao"] == "Aguardar" and c["plano"] is None and pedaco in c["erro_operacao"]


def test_junta_todos_os_erros_numa_correcao():
    assert conferir(contrarias=[], invalidacao=[])["erro_operacao"].count(";") >= 1


def test_explicacao_repetida_nao_vale():
    s = [*SINAIS, sinal("E5", "H1", "ltb", "baixa")]
    d = dossie(sinais=s, direcoes={x["id"]: x["direcao"] for x in s})
    assert "repet" in jz.conferir(resposta(contrarias=[contra(), contra("E5")]), d, ["L1"])["erro_operacao"]


def test_sentido_trocado_e_erro_de_leitura():
    assert "E3" in conferir(contrarias=[contra(sentido="alta")])["erro_leitura"]


def test_contraria_apresentada_como_favoravel():
    assert "E3" in conferir(favoraveis=[{"evidencia": "E3", "sentido": "baixa", "leitura": "x"}])["erro_operacao"]


def test_sinal_a_favor_listado_como_contrario_e_so_aviso():
    c = conferir(contrarias=[contra(), contra("E2", sentido="alta", porque="a estrutura de alta segue valendo aqui")])
    assert c["decisao"] == "Long" and any("E2" in a for a in c["avisos"])


def test_codigo_preenche_o_tempo_e_aponta_o_trocado():
    c = conferir(favoraveis=[{"evidencia": "E1", "sentido": "alta", "leitura": "tendência firme no M15"}])
    assert c["leituras"][0]["tempo"] == "H1" and c["tempos_trocados"] == ["E1"] and c["decisao"] == "Long"


def test_confianca_acima_do_apoio_e_cortada_e_registrada():
    c = conferir(confianca=85)
    assert c["confianca_declarada"] == 85 and c["confianca"] == c["confianca_maxima"] == sn.qualidade(SINAIS, "alta")["maximo"] < 85


def test_aguardar_continua_valido_e_registra_a_omissao():
    c = conferir(decisao="Aguardar", motivo_espera="sem gatilho", contrarias=[], invalidacao=[])
    assert c["decisao"] == "Aguardar" and not c["erro_operacao"] and c["motivo_espera"] == "sem gatilho" and c["omitidas"] == ["E3"]


# ---------- fluxo ----------

def test_sem_plano_de_um_lado_a_opcao_nao_existe():
    assert jz.esquema_juizo(dossie(), ["L1"])["properties"]["decisao"]["enum"] == ["Aguardar", "Long L1"]
    assert jz.esquema_juizo(dossie(), [])["properties"]["decisao"]["enum"] == ["Aguardar"]


def test_so_sinal_com_lado_entra_nas_listas_de_favor_e_contra():
    e = jz.esquema_juizo(dossie(), ["L1"])["properties"]
    assert "E5" not in e["contrarias"]["items"]["properties"]["evidencia"]["enum"] and "E5" in e["gatilho"]["properties"]["evidencias"]["items"]["enum"]
    assert jz.esquema_juizo(dossie(sinais=[]), [])["properties"]["contrarias"]["maxItems"] == 0


def test_debate_completo_e_uma_correcao():
    f = Falsa(lado(), lado("S1") | {"argumentos": [{"bloco": "agora", "evidencias": ["E3"], "texto": "vendedores"}]}, resposta(contrarias=[]), resposta())
    r = jz.braco_debate(dossie(), f.cliente)
    assert r["final"]["decisao"] == "Long" and r["correcoes"] == 1 and "E3" in f.pedidos[3]["messages"][-1]["content"]
    assert f.pedidos[2]["format"]["properties"]["decisao"]["enum"] == ["Aguardar", "Long L1", "Short S1"]
    assert [p["options"]["num_predict"] for p in f.pedidos] == [500, 500, 4000, 1800]


def test_dois_bracos_com_a_mesma_instrucao_e_sem_o_maximo_calculado():
    f = Falsa(resposta())
    jz.braco_unico(dossie(), f.cliente)
    assert jz.PERGUNTAS in jz.SISTEMA_JUIZ and jz.PERGUNTAS in jz.SISTEMA_UNICO
    assert "maximo" not in f.pedidos[0]["messages"][1]["content"] and "saldo" not in f.pedidos[0]["messages"][0]["content"]


# ---------- casos, registro e medidas ----------

def test_casos_novos_sao_ineditos_e_fora_da_rodada():
    from debate import rodar as antigo
    c = rd.casos()
    velhos = {m for _, m in antigo.casos_do_ensaio()}
    assert len(c) == 12 and not {m for _, m in c} & velhos and max(m for _, m in c) < pd.Timestamp("2025-04-01", tz="UTC")
    assert [f"{m:%m-%d %H:%M}" for m in sorted({m for _, m in c})] == ["01-20 06:45", "02-06 12:15", "02-23 17:45", "03-12 23:15"]


def test_banco_proprio_guarda_sinais(tmp_path):
    b = Banco(tmp_path / "d.db")
    b.caso("ensaio3|x", "ensaio3", dossie())
    assert b.dossie("ensaio3|x") == dossie()
    with pytest.raises(ValueError):
        b.caso("rodada|x", "rodada", dossie())


def test_medidas_separam_antes_e_final():
    d = dossie()
    antes, depois = resposta(contrarias=[], confianca=85), resposta()
    r = {"final": jz.conferir(depois, d, ["L1"]) | {"resposta": depois, "erros": []}, "chamadas": {"unico": [{"dados": antes}, {"dados": depois}]}, "correcoes": 1}
    m = md.do_caso(d, r, ["L1"])
    assert m["antes"]["omitidas"] == ["E3"] and m["antes"]["confianca_excede"] and not m["final"]["omitidas"] and not m["final"]["confianca_excede"]
    assert json.dumps(m)
