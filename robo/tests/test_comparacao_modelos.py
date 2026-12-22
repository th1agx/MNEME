"""Comparação de modelos: cliente do Gemini, mesmos dossiês e fichas às cegas. Sem rede."""

import json
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estudos" / "tese"))

from comparacao_modelos import clientes, fichas  # noqa: E402

MENSAGENS = [{"role": "system", "content": "regras"}, {"role": "user", "content": "dossiê"}, {"role": "assistant", "content": "{}"}, {"role": "user", "content": "corrija"}]
ESQUEMA = {"type": "object", "properties": {"a": {"type": "integer"}}}


def resposta(texto='{"a": 1}', fim="STOP"):
    return {"candidates": [{"content": {"parts": [{"text": "penso", "thought": True}, {"text": texto}]}, "finishReason": fim}],
            "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5, "thoughtsTokenCount": 7}, "modelVersion": "gemini-x-001"}


def gemini(respostas, vistos, esperas=None):
    fila = iter(respostas)

    def atender(pedido):
        vistos.append(pedido)
        return next(fila)
    return clientes.Gemini("gemini-x", "segredo", httpx.Client(transport=httpx.MockTransport(atender)), dormir=(esperas if esperas is not None else []).append)


def test_gemini_envia_as_mesmas_mensagens_e_o_mesmo_esquema():
    vistos = []
    r = gemini([httpx.Response(200, json=resposta())], vistos).pedir(MENSAGENS, ESQUEMA, 100, True)
    corpo = json.loads(vistos[0].content)
    assert corpo["systemInstruction"]["parts"] == [{"text": "regras"}]
    assert [(c["role"], c["parts"][0]["text"]) for c in corpo["contents"]] == [("user", "dossiê"), ("model", "{}"), ("user", "corrija")]
    assert corpo["generationConfig"]["responseJsonSchema"] == ESQUEMA
    assert "thinkingLevel" not in corpo["generationConfig"]["thinkingConfig"]
    assert r["dados"] == {"a": 1} and r["texto"] == '{"a": 1}' and r["raciocinio"] == "penso"
    assert (r["tokens_lidos"], r["tokens"], r["tokens_raciocinio"], r["versao"], r["cortada"]) == (10, 12, 7, "gemini-x-001", False)


def test_gemini_sem_raciocinio_usa_o_nivel_minimo_e_a_chave_fica_fora_do_endereco():
    vistos = []
    gemini([httpx.Response(200, json=resposta())], vistos).pedir(MENSAGENS, ESQUEMA, 100, False)
    assert json.loads(vistos[0].content)["generationConfig"]["thinkingConfig"]["thinkingLevel"] == "minimal"
    assert "segredo" not in str(vistos[0].url) and vistos[0].headers["x-goog-api-key"] == "segredo"


def test_gemini_marca_resposta_cortada():
    r = gemini([httpx.Response(200, json=resposta('{"a":', "MAX_TOKENS"))], []).pedir(MENSAGENS, ESQUEMA, 100, True)
    assert r["cortada"] and r["dados"] is None


def test_gemini_espera_no_limite_por_minuto_e_registra():
    vistos, esperas = [], []
    r = gemini([httpx.Response(429, json={"error": {"message": "por minuto"}}), httpx.Response(200, json=resposta())], vistos, esperas).pedir(MENSAGENS, ESQUEMA, 100, True)
    assert len(vistos) == 2 and esperas == [20] and r["falhas"][0]["codigo"] == 429


def test_gemini_para_quando_a_cota_nao_volta():
    with pytest.raises(clientes.SemAcesso, match="429"):
        gemini([httpx.Response(429, json={"error": {"message": "cota"}})] * 9, []).pedir(MENSAGENS, ESQUEMA, 100, True)


def test_gemini_recusa_do_pedido_nao_e_repetida():
    vistos = []
    with pytest.raises(clientes.SemAcesso, match="400"):
        gemini([httpx.Response(400, json={"error": {"message": "esquema"}})] * 2, vistos).pedir(MENSAGENS, ESQUEMA, 100, True)
    assert len(vistos) == 1


def test_fichas_nao_revelam_o_modelo_e_a_chave_fica_separada():
    itens = [{"modelo": m, "caso": c, "braco": "unico", "evidencia": "E1", "explicacao": f"{m[-1]}{c}"} for m in ("modelo-um", "modelo-dois") for c in "abc"]
    visiveis, chave = fichas.embaralhar(itens, semente=7)
    assert "modelo" not in json.dumps([list(f) for f in visiveis]) and "modelo-um" not in json.dumps(visiveis)
    assert len(chave) == 6 and {chave[f["ficha"]]["modelo"] for f in visiveis} == {"modelo-um", "modelo-dois"}
    assert fichas.embaralhar(itens, semente=7)[0] == visiveis


def test_numeros_que_nao_estao_no_dossie():
    assert fichas.inventados("acima de 105784.0 e de 99,50", "N1: 105784 suporte") == ["99,50"]
    assert fichas.inventados("0.50 e +1.2 ATR", "0.5 e 1.2 ATR") == []


def test_nivel_de_raciocinio_proprio_so_vale_onde_o_qwen_raciocina():
    vistos = []
    c = gemini([httpx.Response(200, json=resposta())] * 2, vistos)
    c.nivel = "high"
    for raciocinar in (True, False):
        c.pedir(MENSAGENS, ESQUEMA, 100, raciocinar)
    assert [json.loads(v.content)["generationConfig"]["thinkingConfig"]["thinkingLevel"] for v in vistos] == ["high", "minimal"]


def test_teto_maior_so_muda_as_chamadas_com_raciocinio():
    from comparacao_modelos.rodar_teto import ClienteTeto
    corpos = []
    c = ClienteTeto("m", teto=32768, contexto=40960)
    c._enviar = lambda corpo: corpos.append(corpo) or {"message": {"content": "{}"}}
    for pensar, teto in ((True, 4000), (False, 1800)):
        c.pedir([{"role": "user", "content": "x"}], {}, teto, pensar)
    assert [(x["options"]["num_predict"], x["options"]["num_ctx"]) for x in corpos] == [(32768, 40960), (1800, 40960)]
