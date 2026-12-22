"""Relatório de observabilidade do D1, sobre um banco temporário com respostas inventadas."""

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estudos" / "tese"))
from debate.banco import Banco  # noqa: E402
from debate.dossie import Dossie  # noqa: E402

try:
    from observabilidade import relatorio as ob  # noqa: E402
except ImportError:  # o teste precisa falhar por falta da função, não na coleta
    ob = None

QUANDO = pd.Timestamp("2025-04-03 09:15", tz="UTC")


def dossie(versao=2):
    return Dossie("BTCUSDT", QUANDO.isoformat(), 100.0, 1.0, 0.5, "texto", ["E1", "E2", "E3"], {}, {"E1": "alta", "E2": "baixa", "E3": "sem direção"},
                  {}, [], [], {}, 1, versao=versao)


def chamada(dados=None, tokens=100, lidos=1000, segundos=10.0, cortada=False):
    return {"dados": dados, "texto": "", "raciocinio": "", "tokens": tokens, "tokens_lidos": lidos, "cortada": cortada, "segundos": segundos}


def juizo(**extra):
    return {"interpretacao": [{"evidencia": "E1", "sentido": "alta", "leitura": ""}], "contexto": {"direcao": "alta", "evidencias": ["E1"], "texto": ""},
            "direcao_1h": "alta", "decisao": "Aguardar", "gatilho": {"evidencias": [], "texto": "nenhum"}} | extra


def final(resposta, **extra):
    return {"contexto": "alta", "direcao_1h": "alta", "decisao": "Aguardar", "erro_leitura": "", "erro_operacao": "", "erros": [], "primeiro_erro": "",
            "sem_resposta": resposta is None, "resposta": resposta} | extra


def unico(r=None, chamadas=None, **extra):
    r = r or juizo()
    chamadas = chamadas or [chamada(r)]
    return {"final": final(r, **extra), "chamadas": {"unico": chamadas}, "correcoes": len(chamadas) - 1}


def debate(chamadas_bull=None, invertidos=(), juiz=None):
    lado = {"argumentos": [], "invertidos": list(invertidos), "plano": "nenhum"}
    r = juizo()
    return {"final": final(r), "chamadas": {"bull": chamadas_bull or [chamada(lado, 50, segundos=5.0)], "bear": [chamada(lado, 50, segundos=7.0)], "juiz": juiz or [chamada(r, segundos=30.0)]},
            "correcoes": 0, "bull": lado, "bear": lado}


REGRA = {"final": {"contexto": "sem direção", "direcao_1h": "sem direção", "decisao": "Aguardar"}}


@pytest.fixture
def base(tmp_path):
    caminho = tmp_path / "debate.db"
    banco = Banco(caminho)

    def gravar(chave, origem="ensaio2", versao=2, pronto=True, **respostas):
        banco.caso(f"{origem}|{chave}", origem, dossie(versao))
        for braco, r in respostas.items():
            banco.resposta(f"{origem}|{chave}", braco, r, QUANDO)
        if pronto:
            banco.etapa(f"{origem}|{chave}", "pronto")

    gravar.banco, gravar.caminho = banco, caminho
    return gravar


def medir(base):
    return ob.medir(Banco(base.caminho, so_leitura=True))


def braco(base, nome="unico", grupo="ensaio2 v2"):
    return medir(base)[grupo]["bracos"][nome]


def test_separa_por_origem_e_por_versao_do_dossie(base):
    base("a", "ensaio", 1, unico=unico())
    base("b", "ensaio2", 2, unico=unico())
    base("c", "ensaio2", 3, unico=unico())
    assert {k: v["casos"] for k, v in medir(base).items()} == {"ensaio v1": 1, "ensaio2 v2": 1, "ensaio2 v3": 1}


def test_versao_ausente_do_dossie_aparece_como_sem_versao(base):
    base("a", unico=unico())
    d = json.loads(base.banco.con.execute("SELECT dossie FROM casos").fetchone()[0])
    del d["versao"]
    with base.banco.con as con:
        con.execute("UPDATE casos SET dossie = ?", (json.dumps(d),))
    assert list(medir(base)) == ["ensaio2 sem versão"]


def test_resposta_que_falta_e_lacuna_e_nao_zero(base):
    base("a", pronto=False, unico=unico())
    m = medir(base)["ensaio2 v2"]
    assert m["prontos"] == 0 and m["bracos"]["unico"]["respostas"] == 1
    d = m["bracos"]["debate"]
    assert d["respostas"] == 0 and d["validas"] is None and d["tokens"] is None and d["decisao"] is None and d["tempo"] is None


def test_valida_e_a_que_termina_com_resposta_e_sem_erro(base):
    base("a", unico=unico())
    base("b", unico=unico(erros=["horizonte fora da lista"], erro_operacao="horizonte fora da lista", primeiro_erro="horizonte fora da lista"))
    vazia = unico(erros=["resposta cortada ou fora do formato"], erro_leitura="resposta cortada ou fora do formato")
    vazia["final"] |= {"sem_resposta": True, "resposta": None}
    base("c", unico=vazia)
    x = braco(base)
    assert (x["respostas"], x["validas"], x["sem_resposta"]) == (3, 1, 1)
    assert x["erros_finais"] == {"leitura: resposta cortada ou fora do formato": 1, "operação: horizonte fora da lista": 1}


def test_primeiro_erro_agrupa_por_tipo_sem_ids_nem_planos(base):
    for i, e in enumerate(["sentido técnico trocado: E1 é [alta] e foi lida como baixa", "sentido técnico trocado: E2 é [baixa] e foi lida como alta",
                           "decisão Long com o plano S1, que é do lado contrário", "decisão Short contra a própria direção de 1 hora (alta)", "erro que ninguém previu"]):
        base(str(i), unico=unico(primeiro_erro=e))
    assert braco(base)["primeiros_erros"] == {"leitura: sentido técnico trocado": 2, "operação: plano do lado contrário": 1,
                                             "operação: contra a própria direção de 1 hora": 1, "não classificado": 1}


def test_conta_cortes_e_correcoes_inclusive_da_defesa(base):
    base("a", unico=unico(chamadas=[chamada(None, cortada=True), chamada(juizo())]), debate=debate([chamada(None, cortada=True), chamada({"argumentos": []})]) | {"correcoes": 1})
    assert (braco(base)["cortes"], braco(base)["correcoes"]) == (1, 1)
    d = braco(base, "debate")
    assert (d["cortes"], d["correcoes"]) == (1, 1) and d["primeiros_erros"] == {"defesa: cortada ou fora do formato": 1}


def test_tempo_por_etapa_tem_mediana_maximo_e_correcao_a_parte(base):
    for i, s in enumerate((10.0, 20.0, 60.0)):
        base(str(i), unico=unico(chamadas=[chamada(juizo(), segundos=s)] + ([chamada(juizo(), segundos=3.0)] if i == 2 else [])), debate=debate())
    t = braco(base)["tempo"]
    assert t["unico"] == {"n": 3, "mediana": 20.0, "maximo": 60.0}
    assert t["correção"] == {"n": 1, "mediana": 3.0, "maximo": 3.0}
    assert t["total"] == {"n": 3, "mediana": 20.0, "maximo": 63.0}
    assert set(braco(base, "debate")["tempo"]) == {"bull", "bear", "juiz", "total"}


def test_token_zero_em_chamada_da_llm_e_falta_de_medicao(base):
    base("a", unico=unico(chamadas=[chamada(juizo(), tokens=300, lidos=0)]))
    base("b", unico=unico(chamadas=[chamada(juizo(), tokens=500, lidos=2000)]))
    x = braco(base)
    assert x["tokens"] == {"n": 2, "mediana": 400.0, "maximo": 500.0}
    assert x["tokens_lidos"] == {"n": 1, "mediana": 2000.0, "maximo": 2000.0}


def test_regra_nao_tem_medidas_da_llm(base):
    base("a", regra=REGRA)
    r = braco(base, "regra")
    assert r["decisao"] == {"Aguardar": 1} and r["direcao_1h"] == {"sem direção": 1}
    assert {r[k] for k in ("validas", "tokens", "tempo", "cortes", "correcoes", "trocas_texto")} == {ob.NAO_SE_APLICA}


def test_sentido_trocado_vem_da_contagem_do_estudo(base):
    ruim = juizo(interpretacao=[{"evidencia": "E1", "sentido": "baixa", "leitura": ""}, {"evidencia": "E3", "sentido": "alta", "leitura": ""}],
                 gatilho={"evidencias": ["E2"], "texto": "Varredura de topo em M5 indica alta."})
    base("a", unico=unico(ruim))
    x = braco(base)
    assert x["trocas_texto"] == {"trocadas": 1, "mencoes": 1, "casos": 1}
    assert x["trocas_declaradas"] == {"trocadas": 1, "declaradas": 2, "respostas": 1}
    assert x["lado_inventado"] == 1


def test_campo_que_nao_existia_no_primeiro_ensaio_fica_sem_dado(base):
    antigo = juizo()
    del antigo["interpretacao"]
    r = debate()
    r["final"]["resposta"], r["chamadas"]["juiz"] = antigo, [chamada(antigo)]
    for lado in ("bull", "bear"):
        r[lado] = {"argumentos": []}
    base("a", "ensaio", 1, debate=r, unico=unico(antigo))
    x = braco(base, "debate", "ensaio v1")
    assert x["trocas_declaradas"] is None and x["lado_inventado"] is None and x["argumentos_retirados"] is None
    assert x["trocas_texto"] == {"trocadas": 0, "mencoes": 0, "casos": 0}
    assert braco(base, "unico", "ensaio v1")["argumentos_retirados"] == ob.NAO_SE_APLICA


def test_argumentos_retirados_contam_no_segundo_ensaio(base):
    base("a", debate=debate(invertidos=[{"bloco": "agora", "evidencias": ["E2"], "texto": ""}]))
    assert braco(base, "debate")["argumentos_retirados"] == 2  # o mesmo lado é usado nos dois defensores


def test_resposta_ilegivel_e_contada_e_nao_derruba_o_relatorio(base):
    base("a", unico=unico())
    base("b", unico=unico())
    with base.banco.con as con:
        con.execute("UPDATE respostas SET dados = '{quebrado' WHERE caso = 'ensaio2|b'")
    x = braco(base)
    assert (x["respostas"], x["ilegiveis"], x["validas"]) == (2, 1, 1)


def test_pausas_e_falhas_aparecem_mesmo_sem_caso(base):
    base("a", unico=unico())
    base.banco.etapa("ensaio2|a", "pausa", "espera")
    base.banco.etapa("vivo|BTCUSDT", "falha", "ConnectError")
    assert ob.eventos(Banco(base.caminho, so_leitura=True)) == {"ensaio2": {"pausa": 1}, "vivo": {"falha": 1}}


def test_texto_mostra_lacunas_por_extenso_e_nenhum_resultado_de_mercado(base):
    base("a", pronto=False, unico=unico(), regra=REGRA)
    t = ob.texto(Banco(base.caminho, so_leitura=True))
    assert "sem dado" in t and "não se aplica" in t and "0 de 1" in t
    assert "rodada: nenhum caso" in t
    for proibido in ("lucro", "P&L", "acerto", " R por", "stop", "alvo"):
        assert proibido not in t


def test_banco_vazio_diz_que_nao_ha_casos(base):
    assert medir(base) == {} and "ensaio2: nenhum caso" in ob.texto(Banco(base.caminho, so_leitura=True))


def test_ler_nao_muda_o_banco(base):
    base("a", unico=unico(), debate=debate(), regra=REGRA)
    antes = list(base.banco.con.iterdump())
    ob.texto(Banco(base.caminho, so_leitura=True))
    assert list(base.banco.con.iterdump()) == antes


def test_modulo_nao_importa_simulacao_nem_llm():
    fonte = Path(ob.__file__).read_text()
    assert "simular" not in fonte and "debate.llm" not in fonte and "debate.dados" not in fonte
