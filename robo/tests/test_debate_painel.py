"""Painel do D1: só leitura, resultado oculto no histórico e origem sempre presente."""

import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estudos" / "tese"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from debate import banco as bc  # noqa: E402
from debate import painel as pn  # noqa: E402
from test_debate_fluxo import LONGO, SEM_FUNDING, T0, dossie, velas  # noqa: E402


class Fonte:
    def velas(self, ativo, inicio, agora):
        return velas([100] * 5 + [102] * 5)

    def funding(self, ativo):
        return SEM_FUNDING


@pytest.fixture
def banco(tmp_path):
    b = bc.Banco(tmp_path / "d.db")
    final = {"contexto": "alta", "direcao_1h": "alta", "confianca": 65, "decisao": "Long", "plano": LONGO, "horizonte": 1, "motivo_espera": "nenhum", "erros": [], "avisos": [],
             "resposta": {}}
    for origem in bc.ORIGENS:
        b.caso(f"{origem}|x", origem, dossie())
        b.resposta(f"{origem}|x", "debate", {"final": final, "bull": {}, "bear": {}, "chamadas": {"juiz": [{"raciocinio": "penso", "texto": "bruto"}]}, "segundos": 100, "tokens": 9}, T0)
    return b


def test_resultado_so_aparece_na_trilha_ao_vivo(banco):
    contas = pn.Contas(Fonte())
    ao_vivo = pn.listar(banco, "vivo", contas)[0]
    assert ao_vivo["operacao"]["estado"] == "encerrada" and ao_vivo["operacao"]["r"] > 0 and ao_vivo["simulada"] is True
    for origem in ("ensaio", "rodada"):
        c = pn.listar(banco, origem, contas)[0]
        assert c["origem"] == origem and c["operacao"] is None and c["decisao"] == "Long"


def test_resumo_soma_so_as_encerradas():
    ops = [{"estado": "encerrada", "r": 1.0, "custo": 0.001, "funding": 0.0, "risco": 0.01}, {"estado": "aberta", "r": 9.0, "custo": 0.001, "funding": 0.0, "risco": 0.01}]
    s = pn.somar([{"operacao": o} for o in ops] + [{"operacao": None}])
    assert s == {"abertas": 1, "encerradas": 1, "r_encerradas": 1.0, "r_abertas": 9.0, "custo_r": pytest.approx(0.1), "ganhos": 1}


@pytest.fixture
def servidor(banco, tmp_path):
    s = pn.servidor(0, tmp_path / "d.db", pn.Mercado(), pn.Contas(Fonte()))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_address[1]}"
    s.shutdown()


def status(req):
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_servidor_so_le_e_so_atende_a_propria_maquina(servidor):
    assert status(servidor + "/")[0] == 200
    assert status(urllib.request.Request(servidor + "/api/estado", method="POST", data=b"{}"))[0] == 405
    assert status(urllib.request.Request(servidor + "/api/estado", headers={"Host": "malicioso.example"}))[0] == 403
    assert status(servidor + "/../painel.py")[0] == 404 and status(servidor + "/%2e%2e/banco.py")[0] == 404


def test_estado_e_caso(servidor):
    codigo, corpo = status(servidor + "/api/estado?origem=ensaio")
    assert codigo == 200 and json.loads(corpo)["casos"][0]["id"] == "ensaio|x"
    caso = json.loads(status(servidor + "/api/caso?id=ensaio%7Cx")[1])
    assert caso["raciocinio"] == "penso" and caso["evidencias"]["E1"] == "H4" and "chamadas" not in caso
    assert status(servidor + "/api/estado?origem=real")[0] == 400 and status(servidor + "/api/caso?id=nada")[0] == 404


def test_mensagem_do_fluxo_atualiza_a_vela():
    m = pn.Mercado()
    k = {"t": 1000, "o": "1", "h": "3", "l": "0.5", "c": "2", "v": "7", "i": "5m", "x": False}
    m.receber({"data": {"e": "kline", "E": 5, "s": "BTCUSDT", "k": k}})
    m.receber({"data": {"e": "kline", "E": 6, "s": "BTCUSDT", "k": {**k, "c": "2.5"}}})
    assert m.velas[("BTCUSDT", "5min")] == [[1000, 1.0, 3.0, 0.5, 2.5, 7.0]]
    m.receber({"data": {"e": "kline", "E": 7, "s": "BTCUSDT", "k": {**k, "t": 301000}}})
    assert len(m.velas[("BTCUSDT", "5min")]) == 2


def test_tecnicas_do_historico_param_na_decisao(servidor, monkeypatch):
    vistos = []
    monkeypatch.setattr(pn.Historico, "janela", lambda self, ativo, momento: vistos.append((ativo, momento)) or pn.Dados(velas([1]), None, None))
    monkeypatch.setattr(pn, "ler_tecnicas", lambda ativo, tempo, v, versao: {"tempo": tempo, "velas": len(v)} | ({} if versao == 1 else {"versao": versao}))
    codigo, corpo = status(servidor + "/api/tecnicas?ativo=ETHUSDT&tempo=15min&caso=ensaio%7Cx")
    assert codigo == 200 and json.loads(corpo) == {"tempo": "15min", "velas": 1}
    assert vistos == [("BTCUSDT", T0)]


def test_estado_traz_os_passos_da_analise(banco, tmp_path, servidor):
    banco.etapa("ensaio|x", "bull")
    banco.etapa("ensaio|x", "juiz")
    r = json.loads(status(servidor + "/api/estado?origem=vivo")[1])
    assert [p["etapa"] for p in r["passos"]] == ["bull", "juiz"]


def test_caso_mostra_as_quatro_camadas_separadas(banco):
    d = dossie(deteccoes=[{"id": "E1", "tecnica": "engolfo_alta", "detectou": "engolfo de alta", "direcao": "alta", "tempo": "M15"}],
               glossario={"engolfo_alta": {"nome": "Engolfo de alta", "significado": "sinal de alta", "vale": "v", "limite": "l"}}, versao=2)
    banco.caso("ensaio2|y", "ensaio2", d)
    c = pn.detalhar(banco, "ensaio2|y")
    assert c["deteccoes"][0]["detectou"] == "engolfo de alta" and c["glossario"]["engolfo_alta"]["significado"] == "sinal de alta" and c["versao"] == 2
    assert pn.detalhar(banco, "ensaio|x")["versao"] == 1  # o primeiro ensaio continua abrindo


def test_terceiro_ensaio_abre_do_registro_proprio(banco, tmp_path, monkeypatch):
    from debate_v3.banco import Banco as Banco3
    from test_debate_v3 import dossie as dossie3, resposta
    from debate_v3.juizo import conferir
    caminho = tmp_path / "v3.db"
    b3, d = Banco3(caminho), dossie3()
    b3.caso("ensaio3|x", "ensaio3", d)
    b3.resposta("ensaio3|x", "debate", {"final": conferir(resposta(), d, ["L1"]) | {"erros": [], "resposta": resposta()}, "bull": {}, "bear": {}, "chamadas": {}}, T0)
    monkeypatch.setattr(pn, "CAMINHO_V3", caminho)
    s = pn.servidor(0, tmp_path / "d.db", pn.Mercado(), pn.Contas(Fonte()))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{s.server_address[1]}"
    try:
        casos = json.loads(status(base + "/api/estado?origem=ensaio3")[1])["casos"]
        assert [c["id"] for c in casos] == ["ensaio3|x"] and casos[0]["operacao"] is None
        c = json.loads(status(base + "/api/caso?id=ensaio3%7Cx")[1])
        assert c["versao"] == 3 and c["sinais"][2]["id"] == "E3" and c["condicoes"][0]["id"] == "C1" and c["final"]["leituras"][1]["lista"] == "contrarias"
        assert json.loads(status(base + "/api/estado?origem=ensaio")[1])["casos"][0]["id"] == "ensaio|x"
        monkeypatch.setattr(pn, "CAMINHO_V3", tmp_path / "nao_existe.db")
        assert json.loads(status(base + "/api/estado?origem=ensaio3")[1])["casos"] == []
    finally:
        s.shutdown()
