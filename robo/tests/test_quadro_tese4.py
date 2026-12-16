"""Tese.4: o código calcula os fatos, a LLM interpreta, o filtro confere o que ela afirma contra os fatos."""

import pytest

from mneme.quadro import tese as t3
from mneme.quadro import tese4 as t

NIVEIS = [{"id": "N1", "preco": 96.0, "rotulos": ["suporte H4"]}, {"id": "N2", "preco": 99.0, "rotulos": ["suporte H1"]},
          {"id": "N3", "preco": 106.0, "rotulos": ["resistencia H4"]}]
PLANOS = [{"id": "C1", "lado": 1, "tipo": "recuo", "entrada": 99.0, "stop": 95.75, "alvo": 106.0, "rr": 2.0},
          {"id": "V1", "lado": -1, "tipo": "mercado", "entrada": 100.0, "stop": 102.0, "alvo": 96.0, "rr": 1.6}]
DOSSIE = ("ativo: ETHUSDT\nmomento (UTC): 2026-12-16 10:00\npreço: 100\namplitude média de 1 hora (ATR H1): 1\n\n"
          "E1: H4: tendencia=alta, estrutura=topos e fundos mais altos, adx=30\nE2: H1: tendencia=lateral, adx=12\n"
          "E3: M15: tendencia=baixa, estrutura=topos e fundos mais baixos, adx=20\nE4: M5: tendencia=indefinida, adx=8\n"
          "E5: técnicas na última vela de H1: fvg=baixa, vwap=alta\nE6: técnicas na última vela de H1: fvg=baixa\n"
          "E7: modelo de velas, horizonte 60 min: probabilidade de subir 0.561 (sem calibração validada ao vivo)\n"
          "E8: fluxo da última hora: funding=1.7e-05\nE9: notícias vigentes verificadas: 0, sendo 0 de alta, 0 de baixa e 0 neutras\n"
          "E10: calendário: nenhum evento próximo\n\nníveis:\nN1: 96.0 (-4.0 ATR) - suporte H4\nN2: 99.0 (-1.0 ATR) - suporte H1\n"
          "N3: 106.0 (+6.0 ATR) - resistencia H4\n\nplanos:\nC1: compra recuo")
IDS = [f"E{i}" for i in range(1, 11)]
BOA = {"hipoteses": {"alta": {"a_favor": ["E1", "E7"], "contra": ["E3", "E6"]}, "baixa": {"a_favor": ["E3"], "contra": ["E1"]}},
       "conflitos": [["E1", "E3"]], "cenario": "alta", "plano": "C1", "condicao": "operar", "invalidacao": "N1",
       "tese": "H4 em alta e M15 em baixa estão em conflito; o recuo a 99.0 compra com invalidação em 96.0."}
ESPERA = BOA | {"plano": "aguardar", "condicao": "tempos_em_conflito", "invalidacao": "N2"}


def conferir(resposta, dossie=DOSSIE, planos=PLANOS):
    return t.verificar(resposta, IDS, planos, NIVEIS, dossie)


# --- fatos (código) ----------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("texto, direcao", [
    ("H4: tendencia=alta, adx=30", "alta"), ("M15: tendencia=lateral, adx=3", "sem direção"), ("H1: tendencia=indefinida", "sem direção"),
    ("técnicas na última vela de H1: fvg=baixa, vwap=alta", "mista"), ("técnicas na última vela de H1: fvg=baixa", "baixa"),
    ("técnicas na última vela de H1: nenhum sinal", "sem direção"),
    ("modelo de velas, horizonte 60 min: probabilidade de subir 0.561 (sem calibração)", "alta"),
    ("modelo de velas, horizonte 15 min: probabilidade de subir 0.481 (sem calibração)", "baixa"),
    ("modelo de velas, horizonte 15 min: probabilidade de subir 0.500 (sem calibração)", "sem direção"),
    ("fluxo da última hora: funding=1.7e-05", "sem direção"), ("fluxo da última hora: agressao=-0.2, funding=1e-05", "baixa"),
    ("notícias vigentes verificadas: 3, sendo 2 de alta, 0 de baixa e 1 neutras", "alta"),
    ("notícias vigentes verificadas: 2, sendo 1 de alta, 1 de baixa e 0 neutras", "mista"),
    ("notícias vigentes verificadas: 0, sendo 0 de alta, 0 de baixa e 0 neutras", "sem direção"),
    ("calendário: CPI (USD, impacto alto) em 2026-12-16 13:30", "sem direção"),
])
def test_direcao_de_cada_evidencia_sai_de_regra_fixa(texto, direcao):
    assert t.direcao_evidencia(texto) == direcao


def test_fatos_trazem_estados_conflitos_condicoes_e_nivel_mais_proximo():
    f = t.fatos(DOSSIE, NIVEIS, PLANOS)
    assert f["estados"] == {"H4": "alta", "H1": "lateral", "M15": "baixa", "M5": "indefinida"}
    assert f["conflitos_tempos"] == [("H4", "M15")]
    assert f["condicoes"] == ["tempos_em_conflito", "sem_confirmacao_m15"]
    assert f["nivel_proximo"] == ("N2", -1.0)
    assert f["direcoes"]["E5"] == "mista" and f["direcoes"]["E10"] == "sem direção"


def test_condicoes_seguem_as_regras_da_tese3():
    lateral = DOSSIE.replace("H4: tendencia=alta", "H4: tendencia=lateral").replace("M15: tendencia=baixa", "M15: tendencia=lateral")
    colado = [*NIVEIS, {"id": "N4", "preco": 100.2, "rotulos": ["resistencia M15"]}]
    assert t.fatos(lateral, colado, [])["condicoes"] == ["tempos_sem_direcao", "nivel_colado", "sem_plano"]


def test_cada_condicao_dos_fatos_e_aceita_pelo_conferente_da_tese3():
    """Mesma régua: a condição que o código declara verdadeira, a tese.3 também aceitaria como motivo."""
    for condicao in t.fatos(DOSSIE, NIVEIS, PLANOS)["condicoes"]:
        assert t3._conferir_motivo({"motivo": condicao, "plano": "aguardar", "nivel_citado": "nenhum"}, PLANOS, NIVEIS, DOSSIE) == ""


def test_dossie_da_tese4_acrescenta_o_bloco_de_fatos_sem_mexer_nas_evidencias():
    d = t.montar_dossie(DOSSIE, NIVEIS, PLANOS)
    assert d.startswith(DOSSIE) and "\nfatos (calculados pelo código):\n" in d
    assert "tempos opostos: H4 alta e M15 baixa" in d and "E5: mista" in d
    assert "condições de espera verdadeiras: tempos_em_conflito, sem_confirmacao_m15" in d


def test_esquema_so_deixa_escolher_condicao_verdadeira():
    e = t.esquema_resposta(IDS, PLANOS, NIVEIS, ["tempos_em_conflito"])
    assert e["properties"]["condicao"]["enum"] == ["operar", "tempos_em_conflito", "julgamento"]
    assert "leitura" not in e["properties"] and "motivo" not in e["properties"]


# --- filtro ------------------------------------------------------------------------------------------------------------------------

def test_resposta_coerente_com_os_fatos_e_aceita():
    assert conferir(BOA) == (True, "")
    assert conferir(ESPERA) == (True, "")


@pytest.mark.parametrize("troca, motivo", [
    ({"hipoteses": {"alta": {"a_favor": ["E3"], "contra": ["E6"]}, "baixa": {"a_favor": [], "contra": []}}}, "E3 é baixa"),
    ({"hipoteses": {"alta": {"a_favor": ["E1"], "contra": ["E8"]}, "baixa": {"a_favor": [], "contra": []}}}, "E8 é sem direção"),
    ({"hipoteses": {"alta": {"a_favor": ["E1"], "contra": []}, "baixa": {"a_favor": [], "contra": []}}}, "nada contra"),
    ({"hipoteses": {"alta": {"a_favor": ["E99"], "contra": ["E3"]}, "baixa": {"a_favor": [], "contra": []}}}, "não existe"),
    ({"conflitos": [["E1", "E2"]]}, "E1 alta e E2 sem direção"),
    ({"conflitos": [["E1", "E1"]]}, "consigo"),
    ({"conflitos": [], "tese": "Há conflito entre as evidências."}, "sem conflito real"),
    ({"condicao": "tempos_sem_direcao"}, "não é verdadeira"),
    ({"condicao": "tempos_em_conflito"}, "operar"),
    ({"invalidacao": "N3"}, "lado"),
    ({"cenario": "baixa"}, "contra o próprio cenário"),
    ({"tese": "H1 em baixa e conflito entre E1 e E3."}, "H1 baixa"),
    ({"tese": "Estrutura de H4 com topos e fundos mais baixos; conflito entre E1 e E3."}, "estrutura"),
    ({"tese": "Conflito entre E1 e E3, preço perto do suporte."}, "proximidade"),
    ({"tese": "Conflito entre E1 e E3, alvo em 123.4."}, "número"),
])
def test_filtro_recusa_o_que_nao_cabe_nos_fatos(troca, motivo):
    aceita, recusa = conferir(BOA | troca)
    assert not aceita and recusa, motivo


def test_aguardar_exige_invalidacao_do_lado_do_cenario():
    assert conferir(ESPERA | {"invalidacao": "N3"})[0] is False  # cenário de alta não se invalida acima do preço
    assert conferir(ESPERA | {"cenario": "baixa", "invalidacao": "N3",
                              "hipoteses": {"alta": {"a_favor": ["E1"], "contra": ["E3"]}, "baixa": {"a_favor": ["E3"], "contra": ["E1"]}}}) == (True, "")
    assert conferir(ESPERA | {"cenario": "lateral", "invalidacao": "N3"}) == (True, "")


def test_conflito_entre_tempos_sem_tempos_opostos_e_recusado():
    sem_oposto = DOSSIE.replace("M15: tendencia=baixa", "M15: tendencia=lateral")
    resposta = ESPERA | {"condicao": "sem_confirmacao_m15", "conflitos": [["E1", "E5"]], "tese": "Os tempos estão em conflito.",
                         "hipoteses": {"alta": {"a_favor": ["E1"], "contra": ["E6"]}, "baixa": {"a_favor": ["E6"], "contra": ["E1"]}}}
    assert conferir(resposta, sem_oposto) == (False, "texto diz que os tempos estão em conflito, mas nenhum tempo é oposto a outro")


def test_julgamento_permite_aguardar_sem_condicao_objetiva():
    assert conferir(ESPERA | {"condicao": "julgamento"}) == (True, "")


# --- afirmações de estado no texto ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("texto, afirmacoes", [
    ("H4 e H1 são laterais, mas M15 está baixa.", [("H4", "lateral"), ("H1", "lateral"), ("M15", "baixa")]),
    ("H4 e H1 são, cada um, lateral ou indefinida.", []),
    ("H4 é lateral, H1 é indefinida, M15 é indefinida e M5 é baixa.", [("H4", "lateral"), ("H1", "indefinida"), ("M15", "indefinida"), ("M5", "baixa")]),
    ("Os tempos estão em conflito, com H4, H1 e M15 indefinidos, enquanto M5 é alta.", [("H4", "indefinida"), ("H1", "indefinida"), ("M15", "indefinida"), ("M5", "alta")]),
    ("Tendência de baixa no H1.", [("H1", "baixa")]),
    ("Nenhum tempo é alta nem baixa em H4.", []),
    ("H4 lateral com técnicas de alta.", [("H4", "lateral")]),
    ("H4 em alta e M15 em baixa estão em conflito.", [("H4", "alta"), ("M15", "baixa")]),
])
def test_afirmacoes_de_estado_leem_plural_e_sujeito_composto(texto, afirmacoes):
    assert t.afirmacoes_de_estado(texto) == afirmacoes


# --- auditoria comum às duas versões -------------------------------------------------------------------------------------------------

def test_auditoria_conta_classificacao_falsa_da_tese3():
    lateral = DOSSIE.replace("H4: tendencia=alta", "H4: tendencia=lateral").replace("M15: tendencia=baixa", "M15: tendencia=indefinida")
    resposta = {"plano": "aguardar", "motivo": "tempos_em_conflito", "nivel_citado": "nenhum",
                "leitura": {"h4": "lateral", "h1": "lateral", "m15": "indefinida", "m5": "indefinida"},
                "tese": "H4 e H1 são laterais, M15 é baixa. Há conflito entre os tempos."}
    falsas = t.auditar(resposta, lateral, NIVEIS, PLANOS, "tese.3")
    assert sorted(f["tipo"] for f in falsas) == ["condicao", "conflito", "estado"]


def test_auditoria_nao_acusa_frase_correta_com_plural():
    lateral = DOSSIE.replace("H4: tendencia=alta", "H4: tendencia=lateral").replace("M15: tendencia=baixa", "M15: tendencia=alta")
    resposta = {"plano": "aguardar", "motivo": "sem_plano", "leitura": {}, "tese": "H4 e H1 são laterais, M15 é alta."}
    assert [f["tipo"] for f in t.auditar(resposta, lateral, NIVEIS, PLANOS, "tese.3")] == ["condicao"]  # só o motivo, que é falso
