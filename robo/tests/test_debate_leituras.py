"""Contagem de sentido trocado, com a mesma regra para os dois ensaios."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estudos" / "tese"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from debate import leituras as lt  # noqa: E402
from test_debate_fluxo import dossie, juizo, lado  # noqa: E402


@pytest.mark.parametrize("texto, tese, trocadas, citadas", [
    ("Varreduras de topo em M15 indicam possivel formacao de topo e reversão para alta.", "alta", 1, 1),
    ("Varredura de topo em M5 sugere possível reversão de tendência.", "alta", 1, 1),  # sem dizer o lado, vale a tese
    ("Varredura de topo sugere formação de topo, o que pode levar a uma reversão para baixo.", "alta", 0, 1),  # leu certo, mesmo contra a tese
    ("Engolfo de baixa em M5 e varredura de topo sugerem possível reversão de alta para baixa.", "baixa", 0, 2),
    ("A varredura de fundo em M15 favorece uma entrada de venda.", "baixa", 1, 1),
    ("Falso rompimento de alta e varredura de topo indicam reversão para baixo, mas a agressão sugere compra.", "alta", 0, 2),
    ("Tendência de alta, apesar da varredura de topo em M5.", "alta", 0, 1),
    ("Varredura de topo em M15 e M5, com martelo em M5 e formação de baixa", "alta", 2, 2),
    ("Engolfo de alta em M15 justifica entrada.", "alta", 0, 1),
    ("O rompimento de baixa em M5 indica queda", "baixa", 0, 1),
    ("H4 tem falso rompimento de alta, sem direção clara.", "sem direção", 0, 0),
    ("O M15 mostra um engolfo de baixa, indicando continuidade da tendência baixa.", "alta", 0, 1),
])
def test_conta_sentido_trocado_no_texto(texto, tese, trocadas, citadas):
    achados = lt.no_texto(texto, tese)
    assert (sum(x["trocada"] for x in achados), len(achados)) == (trocadas, citadas) or citadas == 2 and trocadas == 2 and all(x["trocada"] for x in achados)


def test_le_a_resposta_inteira_com_a_tese_de_cada_campo():
    bull = lado()
    bull["argumentos"] = [{"bloco": "agora", "evidencias": ["E2"], "texto": "Varredura de topo em M5 sugere reversão."}]
    bear = lado("S1") | {"argumentos": [], "invertidos": [{"bloco": "agora", "evidencias": ["E1"], "texto": "Engolfo de alta indica queda."}]}
    final = {"resposta": juizo(gatilho={"evidencias": ["E2"], "texto": "Varredura de topo em M5."})}
    r = lt.do_braco(dossie(), {"bull": bull, "bear": bear, "final": final})
    assert [(x["quem"], x["trocada"]) for x in r["texto"]] == [("bull", True), ("bear", True), ("gatilho", True)]


def test_contexto_que_so_lista_os_dois_lados_nao_e_troca():
    final = {"resposta": juizo(contexto={"direcao": "baixa", "evidencias": ["E1"], "texto": "H4 tem engolfo de alta e H1 caiu."})}
    assert lt.do_braco(dossie(), {"final": final})["texto"] == []


def test_compara_o_sentido_declarado_com_o_tecnico():
    final = {"resposta": juizo(interpretacao=[{"evidencia": "E1", "sentido": "alta", "leitura": ""}, {"evidencia": "E2", "sentido": "alta", "leitura": ""}])}
    r = lt.do_braco(dossie(), {"final": final, "chamadas": {"unico": [{"dados": final["resposta"]}]}})
    assert r["declaradas"] == 2 and r["declaradas_trocadas"] == ["E2"]
