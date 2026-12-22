"""Painel do D1: técnicas desenhadas, o que delas chega à IA e o raciocínio ao vivo."""

import json
import sys
from pathlib import Path

import httpx
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estudos" / "tese"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from debate import dados as dd  # noqa: E402
from debate import dossie as ds  # noqa: E402
from debate import rodar  # noqa: E402
from debate import tecnicas as tc  # noqa: E402
from debate.llm import Cliente  # noqa: E402
from test_debate_dossie import FIM, passeio  # noqa: E402


@pytest.fixture(scope="module")
def velas():
    return passeio()


def dados_de(velas):
    vazio = pd.Series(dtype=float, index=pd.DatetimeIndex([], tz="UTC"))
    return dd.cortar(velas, vazio, vazio, FIM)


@pytest.mark.parametrize("tempo, nome", [("1h", "H1"), ("15min", "M15"), ("5min", "M5")])
def test_marca_de_ia_confere_com_o_dossie_de_verdade(velas, tempo, nome):
    d = dados_de(velas)
    texto = ds.montar("BTCUSDT", FIM, d)
    rotulos = " ".join(r for n in texto.niveis if abs(n["preco"] - texto.preco) <= 3 * texto.atr_h1 for r in n["rotulos"])
    t = tc.ler("BTCUSDT", tempo, d.velas)
    assert t["horizontais"]
    for h in t["horizontais"]:
        if h["grupo"] != "fibonacci":
            assert h["ia"] is (f"{h['chave']} {nome}" in rotulos), h


@pytest.mark.parametrize("tempo, nome", [("1h", "H1"), ("15min", "M15"), ("5min", "M5"), ("4h", "H4")])
def test_tabela_mostra_deteccao_e_significado_e_confere_com_o_dossie(velas, tempo, nome):
    d = dados_de(velas)
    recebidas = {(x["tecnica"], x["detectou"]) for x in ds.montar("BTCUSDT", FIM, d).deteccoes if x["tempo"] == nome}
    t = tc.ler("BTCUSDT", tempo, d.velas)
    assert all(x["achado"] and x["significado"] and x["limite"] and x["direcao"] in ("alta", "baixa", "sem direção") for x in t["tabela"])
    for x in t["tabela"]:
        if x["chave"] not in ("medidas", None):
            assert x["ia"] is ((x["chave"], x["achado"]) in recebidas), x
    tem_fib = tempo in ("1h", "15min")
    assert all(x["ia"] is tem_fib for x in t["tabela"] if x["chave"] in ("fibonacci", "lta", "ltb"))
    assert all(x["ia"] is tem_fib for x in t["linhas"])


def test_caso_do_primeiro_ensaio_continua_dizendo_que_a_ia_nao_recebia_fibonacci(velas):
    t = tc.ler("BTCUSDT", "15min", dados_de(velas).velas, versao=1)
    assert not any(x["ia"] for x in t["tabela"] if x["chave"] in ("fibonacci", "lta", "ltb")) and not any(x["ia"] for x in t["linhas"])
    assert not any(h["ia"] for h in t["horizontais"] if h["grupo"] == "fibonacci")


def test_h4_so_manda_a_leitura_nunca_os_niveis(velas):
    t = tc.ler("BTCUSDT", "4h", dados_de(velas).velas)
    assert not any(h["ia"] for h in t["horizontais"])


def test_tecnicas_nao_mudam_com_o_futuro(velas):
    v = velas.copy()
    v.loc[v.index >= FIM] *= 3
    assert tc.ler("BTCUSDT", "15min", dados_de(velas).velas) == tc.ler("BTCUSDT", "15min", dados_de(v).velas)


def test_fluxo_da_llm_da_a_mesma_resposta_e_mostra_o_meio():
    pedidos, visto = [], []

    def responder(req):
        c = json.loads(req.content)
        pedidos.append(c)
        fim = {"eval_count": 5, "prompt_eval_count": 9, "done_reason": "stop"}
        if not c["stream"]:
            return httpx.Response(200, json={"message": {"content": '{"a": 1}', "thinking": "penso muito"}, **fim})
        partes = [{"message": {"content": "", "thinking": "penso "}}, {"message": {"content": "", "thinking": "muito"}}, {"message": {"content": '{"a": 1}'}}, {"message": {"content": ""}, **fim}]
        return httpx.Response(200, text="\n".join(json.dumps(p) for p in partes))

    http = httpx.Client(transport=httpx.MockTransport(responder))
    a = Cliente(cliente=http).pedir([], {}, 10, True)
    b = Cliente(cliente=http, ao_pensar=lambda r, t: visto.append((r, t))).pedir([], {}, 10, True)
    assert {k: v for k, v in a.items() if k != "segundos"} == {k: v for k, v in b.items() if k != "segundos"}
    assert visto[-1] == ("penso muito", '{"a": 1}')
    assert {k: v for k, v in pedidos[0].items() if k != "stream"} == {k: v for k, v in pedidos[1].items() if k != "stream"}


def test_espera_de_novo_se_a_trava_abriu_no_horario_do_gravador(monkeypatch, tmp_path):
    livres = iter([True, False, True, True])  # livre, trava abre já no horário do gravador, depois livre
    chamadas = []

    class Falso:
        def pedir(self, *a, **k):
            chamadas.append(1)
            return {}

    monkeypatch.setattr(rodar, "PASTA", tmp_path)
    monkeypatch.setattr(rodar, "pode_usar_a_llm", lambda: next(livres))
    monkeypatch.setattr(rodar.time, "sleep", lambda s: None)
    rodar.ClienteQueEspera(Falso()).pedir()
    assert chamadas == [1] and next(livres, None) is None
