"""Estudo D1: debate, conferência, simulação e registro. LLM de mentira só na borda da rede."""

import json
import sqlite3
import sys
from pathlib import Path

import httpx
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estudos" / "tese"))
from debate import banco as bc  # noqa: E402
from debate import debate as db  # noqa: E402
from debate import rodar  # noqa: E402
from debate import simular as sm  # noqa: E402
from debate.dossie import Dossie  # noqa: E402
from debate.llm import Cliente  # noqa: E402

T0 = pd.Timestamp("2025-04-10 14:30", tz="UTC")
LONGO = {"id": "L1", "lado": 1, "tipo": "mercado", "entrada": 100.0, "stop": 99.0, "alvo": 102.0, "rr": 1.6, "custo_r": 0.14, "obstaculos": 0}
CURTO = {"id": "S1", "lado": -1, "tipo": "recuo", "entrada": 101.0, "stop": 102.0, "alvo": 99.0, "rr": 1.6, "custo_r": 0.14, "obstaculos": 0}
CURTO2 = {**CURTO, "id": "S2"}


def dossie(**troca):
    base = dict(ativo="BTCUSDT", momento=T0.isoformat(), preco=100.0, atr_h1=1.0, atr_m15=0.5, texto="E1: H4\nE2: H1", ids=["E1", "E2"],
                evidencias={"E1": "H4", "E2": "H1"}, direcoes={"E1": "alta", "E2": "baixa"}, estados={"H4": "alta", "H1": "alta", "M15": "lateral", "M5": "alta"},
                niveis=[], planos=[LONGO, CURTO, CURTO2], fontes={}, m5_fechou=1)
    return Dossie(**(base | troca))


def lado(plano="L1", horizonte=2, args=1):
    return {"argumentos": [{"bloco": "agora", "evidencias": ["E2" if plano.startswith("S") else "E1"], "texto": "compradores"}] * args, "plano": plano, "horizonte": horizonte, "porque": "x"}


def juizo(**troca):
    base = {"contexto": {"direcao": "alta", "evidencias": ["E1"], "texto": "x"}, "direcao_1h": "alta", "confianca": 65, "gatilho": {"evidencias": ["E1"], "texto": "x"},
            "decisao": "Long", "plano": "L1", "horizonte": 4, "motivo_espera": "nenhum", "depende_de": "x", "mudaria_se": "y"}
    return base | troca


class Falsa:
    """Servidor do Ollama de mentira: devolve respostas na ordem e guarda os pedidos."""

    def __init__(self, *respostas):
        self.respostas, self.pedidos = list(respostas), []

    def __call__(self, req):
        self.pedidos.append(json.loads(req.content))
        r = self.respostas.pop(0)
        return httpx.Response(200, json={"message": {"content": r if isinstance(r, str) else json.dumps(r), "thinking": "penso"}, "eval_count": 50,
                                         "prompt_eval_count": 900, "done_reason": "stop"})

    @property
    def cliente(self):
        return Cliente(cliente=httpx.Client(transport=httpx.MockTransport(self)))


# ---------- debate ----------

def test_bull_e_bear_nao_se_veem_e_o_juiz_ve_os_dois():
    f = Falsa(lado(), lado("S1"), juizo())
    r = db.braco_debate(dossie(), f.cliente)
    bull, bear, juiz = (p["messages"][1]["content"] for p in f.pedidos)
    assert "compradores" not in bull and "compradores" not in bear and juiz.count("compradores") == 2
    assert [p["think"] for p in f.pedidos] == [False, False, True]
    assert [p["options"]["num_predict"] for p in f.pedidos] == [500, 500, 4000]
    assert {p["options"]["num_ctx"] for p in f.pedidos} == {12288} and {p["options"]["temperature"] for p in f.pedidos} == {0}
    assert r["final"]["decisao"] == "Long" and r["final"]["plano"]["id"] == "L1" and r["final"]["horizonte"] == 4


def test_cada_defensor_so_escolhe_plano_do_seu_lado_e_o_juiz_so_o_proposto():
    f = Falsa(lado(), lado("S1"), juizo())
    db.braco_debate(dossie(), f.cliente)
    planos = [p["format"]["properties"]["plano"]["enum"] for p in f.pedidos]
    assert planos == [["L1", "nenhum"], ["S1", "S2", "nenhum"], ["L1", "S1", "nenhum"]]


def test_ordem_de_fala_alterna_por_sorteio_fixo():
    ordens = {db.bull_primeiro(f"BTCUSDT|{i}") for i in range(20)}
    assert ordens == {True, False}
    assert db.bull_primeiro("a") == db.bull_primeiro("a")


def test_chamada_unica_tem_o_mesmo_teto_e_a_mesma_instrucao():
    f = Falsa(juizo())
    r = db.braco_unico(dossie(), f.cliente)
    assert f.pedidos[0]["options"]["num_predict"] == 5000 and f.pedidos[0]["think"] is True
    assert db.PERGUNTAS in f.pedidos[0]["messages"][0]["content"] and db.PERGUNTAS in db.SISTEMA_JUIZ
    assert r["final"]["decisao"] == "Long"


def test_esperar_com_direcao_e_valido():
    f = Falsa(juizo(decisao="Aguardar", plano="nenhum", motivo_espera="sem gatilho"))
    r = db.braco_unico(dossie(), f.cliente)
    assert r["final"]["direcao_1h"] == "alta" and r["final"]["decisao"] == "Aguardar" and not r["final"]["erros"] and len(f.pedidos) == 1


def test_uma_correcao_por_braco_com_o_motivo():
    f = Falsa(juizo(plano="S1"), juizo())
    r = db.braco_unico(dossie(), f.cliente)
    c = f.pedidos[1]
    assert c["think"] is False and c["options"]["num_predict"] == 1000 and "plano" in c["messages"][-1]["content"]
    assert r["correcoes"] == 1 and r["final"]["decisao"] == "Long"


def test_erro_de_operacao_que_persiste_preserva_a_direcao():
    f = Falsa(juizo(plano="S1"), juizo(plano="S1"))
    r = db.braco_unico(dossie(), f.cliente)["final"]
    assert r["decisao"] == "Aguardar" and r["plano"] is None and r["direcao_1h"] == "alta" and r["erros"]


def test_resposta_cortada_vira_sem_direcao_e_o_caso_continua():
    f = Falsa('{"contexto":', '{"contexto":')
    r = db.braco_unico(dossie(), f.cliente)["final"]
    assert r["direcao_1h"] == "sem direção" and r["decisao"] == "Aguardar" and r["confianca"] == 50 and r["sem_resposta"]


@pytest.mark.parametrize("troca, operacao", [({"direcao_1h": "baixa"}, True), ({"plano": "nenhum"}, True), ({"plano": "L9"}, True),
                                              ({"direcao_1h": "subindo"}, False), ({"contexto": {"direcao": "alta", "evidencias": ["E9"], "texto": ""}, "gatilho": {"evidencias": [], "texto": ""}}, False)])
def test_conferencia_separa_leitura_de_operacao(troca, operacao):
    c = db.conferir(juizo(**troca), dossie(), ["L1", "S1"])
    assert bool(c["erro_operacao"]) is operacao and bool(c["erro_leitura"]) is (not operacao)


def test_sem_direcao_tem_confianca_50():
    c = db.conferir(juizo(direcao_1h="sem direção", confianca=80, decisao="Aguardar", plano="nenhum"), dossie(), ["L1"])
    assert c["confianca"] == 50


def test_regra_de_referencia():
    assert db.braco_regra(dossie())["decisao"] == "Long"
    contra = db.braco_regra(dossie(estados={"H4": "baixa", "H1": "alta", "M15": "lateral", "M5": "alta"}))
    assert contra["decisao"] == "Aguardar" and contra["direcao_1h"] == "sem direção"
    sem_gatilho = db.braco_regra(dossie(m5_fechou=-1))
    assert sem_gatilho["decisao"] == "Aguardar" and sem_gatilho["direcao_1h"] == "alta"
    assert db.braco_regra(dossie(estados={"H4": "baixa", "H1": "lateral", "M15": "lateral", "M5": "baixa"}, m5_fechou=-1))["plano"]["id"] == "S1"


# ---------- simulação ----------

def velas(precos, inicio=T0):
    p = np.array(precos, float)
    return pd.DataFrame({"abertura": p, "maxima": p + 0.05, "minima": p - 0.05, "fechamento": p}, index=pd.date_range(inicio, periods=len(p), freq="1min"))


SEM_FUNDING = pd.Series(dtype=float, index=pd.DatetimeIndex([], tz="UTC"))


def test_alvo_desconta_taxa_e_slippage():
    r = sm.simular(LONGO, velas([100] * 5 + [102] * 5), T0, "BTCUSDT", 1, SEM_FUNDING)
    assert r["estado"] == "encerrada" and r["saida_por"] == "alvo"
    assert r["bruto"] == pytest.approx(0.02) and r["custo"] == pytest.approx(7e-4 + 7e-4 * 1.02)
    assert r["r"] == pytest.approx((r["bruto"] - r["custo"]) / 0.01)


def test_stop_paga_mais_e_custo_em_dobro_dobra():
    v = velas([100] * 5 + [98.9] * 5)
    a, b = (sm.simular(LONGO, v, T0, "BTCUSDT", 1, SEM_FUNDING, vezes_custo=k) for k in (1, 2))
    assert a["saida_por"] == "stop" and a["custo"] > 14e-4 and b["custo"] == pytest.approx(2 * a["custo"])


def test_espera_aberta_e_sem_gatilho():
    assert sm.simular(CURTO, velas([100] * 10), T0, "BTCUSDT", 1, SEM_FUNDING)["estado"] == "esperando entrada"
    assert sm.simular(CURTO, velas([100] * 61), T0, "BTCUSDT", 1, SEM_FUNDING)["estado"] == "não entrou"
    aberta = sm.simular(LONGO, velas([100] * 5 + [101] * 5), T0, "BTCUSDT", 1, SEM_FUNDING)
    assert aberta["estado"] == "aberta" and aberta["r"] > 0 and aberta["parcial"]


def test_cancela_se_o_preco_andou_e_o_stop_ficou_curto():
    r = sm.simular(LONGO, velas([99.3] * 10), T0, "BTCUSDT", 1, SEM_FUNDING)
    assert r["estado"] == "não entrou" and "stop" in r["porque"] and r["r"] == 0


def test_saida_por_tempo_no_horizonte_escolhido():
    r = sm.simular(LONGO, velas([100] * 130), T0, "BTCUSDT", 2, SEM_FUNDING)
    assert r["saida_por"] == "tempo" and pd.Timestamp(r["saida_em"]) - pd.Timestamp(r["entrada_em"]) == pd.Timedelta(hours=2)


def test_funding_entra_com_o_sinal_da_posicao():
    f = pd.Series([1e-3], index=[T0 + pd.Timedelta(minutes=30)])
    v = velas([100] * 130)
    compra = sm.simular(LONGO, v, T0, "BTCUSDT", 2, f)
    venda = sm.simular({**LONGO, "lado": -1, "stop": 101.0, "alvo": 98.0}, v, T0, "BTCUSDT", 2, f)
    assert compra["funding"] == pytest.approx(1e-3) and venda["funding"] == pytest.approx(-1e-3)


# ---------- registro e travas ----------

def test_registro_so_acrescenta(tmp_path):
    b = bc.Banco(tmp_path / "d.db")
    b.caso("c", "ensaio", dossie())
    b.resposta("c", "debate", {"final": {"decisao": "Long"}}, T0)
    b.resposta("c", "debate", {"final": {"decisao": "Short"}}, T0)
    assert b.respostas("c")["debate"]["final"]["decisao"] == "Long"
    with pytest.raises(ValueError):
        b.caso("d", "inventada", dossie())


def test_leitor_nao_escreve(tmp_path):
    bc.Banco(tmp_path / "d.db")
    with pytest.raises(sqlite3.OperationalError):
        bc.Banco(tmp_path / "d.db", so_leitura=True).etapa("c", "bull", "começou")


def test_casos_do_ensaio_ficam_fora_do_periodo_do_estudo():
    ensaio, rodada = rodar.casos_do_ensaio(), rodar.casos_da_rodada()
    assert len(ensaio) == 12 and len({a for a, _ in ensaio}) == 3 and all(f"{m:%Y-%m}" == "2025-04" for _, m in ensaio)
    assert len(rodada) == 1620 and rodada[0][1] == pd.Timestamp("2025-05-01", tz="UTC")
    assert max(m for _, m in rodada) + pd.Timedelta(hours=9, minutes=10) < pd.Timestamp("2026-02-01", tz="UTC")


def test_rodada_exige_congelamento_e_aceite(tmp_path):
    with pytest.raises(PermissionError, match="congel"):
        rodar.conferir_congelamento(tmp_path / "nao_existe.json")


@pytest.mark.parametrize("minuto, pausa", [(0, True), (19, True), (20, False), (59, False)])
def test_pausa_no_horario_do_gravador(minuto, pausa):
    assert rodar.horario_do_gravador(T0.replace(minute=minuto)) is pausa
