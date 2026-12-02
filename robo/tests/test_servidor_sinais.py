"""Servidor de sinais: lê o diário só para leitura, mostra só o cenário escolhido e guarda o "entrei" da pessoa."""

import json
import sqlite3
import threading
import urllib.error
import urllib.request

import pandas as pd
import pytest

from mneme.digitais.servidor_sinais import Servidor, criar_servidor
from mneme.motor.diario import Diario

CHAVE = "k" * 32
AGORA = pd.Timestamp("2026-11-16T14:03:00Z")


def registrar(d: Diario, estrategia: str, vela: pd.Timestamp, acao: str = "CALL", tipo: str = "operada", payout: float = 0.85, motivos_recusa: tuple[str, ...] = (), tamanho: float = 1.0) -> str:
    chave = f"{estrategia}|{vela.isoformat()}"
    d.registrar(chave=chave, estrategia=estrategia, mercado="cripto", ativo=estrategia.split("|")[0], modalidade="expiracao_fixa", vela=vela,
                decidido_em=vela + pd.Timedelta(minutes=5, seconds=5), latencia_s=5.0, direcao=1 if acao == "CALL" else -1, forca=0.1,
                expectativa=0.02, evidencia={}, motivo="", motivos_recusa=motivos_recusa, contexto=(),
                sinal={"acao": acao, "entrada_em": (vela + pd.Timedelta(minutes=6)).isoformat(), "expiracao_min": 5, "preco_referencia": 3100.0, "payout": payout},
                tipo=tipo, tamanho=tamanho)
    return chave


@pytest.fixture
def ambiente(tmp_path):
    d = Diario(tmp_path / "diario.db")
    cenario = tmp_path / "cenario.json"
    cenario.write_text(json.dumps({"estrategias": ["ETHUSDT|expiracao_fixa|5m|5m"], "cenario": "ETH 5 min"}))
    s = Servidor(tmp_path / "diario.db", cenario, tmp_path / "entradas.db", CHAVE, relogio=lambda: AGORA)
    http = criar_servidor(s, "127.0.0.1", 0)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield d, s, f"http://127.0.0.1:{http.server_address[1]}", tmp_path
    http.shutdown()


def pedir(url, chave=CHAVE, corpo=None):
    req = urllib.request.Request(url, data=None if corpo is None else json.dumps(corpo).encode(), headers={"x-mneme-chave": chave, "content-type": "application/json"},
                                 method="GET" if corpo is None else "POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def test_so_o_cenario_escolhido_e_so_com_a_chave(ambiente):
    d, _, base, _ = ambiente
    eth = registrar(d, "ETHUSDT|expiracao_fixa|5m|5m", pd.Timestamp("2026-11-16T13:55:00Z"))
    registrar(d, "SOLUSDT|expiracao_fixa|1m|5m", pd.Timestamp("2026-11-16T13:55:00Z"), "PUT")
    registrar(d, "ETHUSDT|expiracao_fixa|5m|5m", pd.Timestamp("2026-11-16T12:00:00Z"))  # velho demais
    assert pedir(f"{base}/api/sinais", chave="x" * 32)[0] == 401
    status, r = pedir(f"{base}/api/sinais")
    assert status == 200 and r["agora"].startswith("2026-11-16T14:03")
    assert [s["id"] for s in r["sinais"]] == [eth]
    assert r["sinais"][0] | {} == {"id": eth, "ativo": "ETHUSDT", "tempo_grafico": "5m", "direcao": "CALL", "expiracao_min": 5, "entrada_em": "2026-11-16T14:01:00+00:00",
                                   "decidido_em": "2026-11-16T14:00:05+00:00", "estrategia": "ETHUSDT|expiracao_fixa|5m|5m", "cenario": "ETH 5 min",
                                   "preco_referencia": 3100.0, "resultado": None}


def test_resultado_aparece_quando_o_motor_apura(ambiente):
    d, _, base, _ = ambiente
    eth = registrar(d, "ETHUSDT|expiracao_fixa|5m|5m", pd.Timestamp("2026-11-16T13:55:00Z"))
    d.encerrar(eth, {"resultado": "perda", "pnl": -1.0, "preco_entrada": 3100.0, "preco_saida": 3090.0, "encerrado_por": "expiracao"}, AGORA)
    assert pedir(f"{base}/api/sinais")[1]["sinais"][0]["resultado"] == "perda"


def test_placar_do_dia_e_ultimo_sinal(ambiente):
    """O card mostra o último sinal (mesmo fora da janela) e o placar desde a meia-noite de Brasília."""
    d, _, base, _ = ambiente
    ontem = registrar(d, "ETHUSDT|expiracao_fixa|5m|5m", pd.Timestamp("2026-11-16T02:00:00Z"))  # 23h de ontem em Brasília
    cedo = registrar(d, "ETHUSDT|expiracao_fixa|5m|5m", pd.Timestamp("2026-11-16T09:00:00Z"), "PUT")
    tarde = registrar(d, "ETHUSDT|expiracao_fixa|5m|5m", pd.Timestamp("2026-11-16T12:00:00Z"))
    registrar(d, "SOLUSDT|expiracao_fixa|1m|5m", pd.Timestamp("2026-11-16T13:00:00Z"))  # fora do cenário
    fim = {"pnl": 0.0, "preco_entrada": 1.0, "preco_saida": 1.0, "encerrado_por": "expiracao"}
    d.encerrar(ontem, {**fim, "resultado": "ganho"}, AGORA)
    d.encerrar(cedo, {**fim, "resultado": "perda"}, AGORA)
    d.encerrar(tarde, {**fim, "resultado": "ganho"}, AGORA)
    r = pedir(f"{base}/api/sinais")[1]
    assert r["sinais"] == []
    assert r["dia"] == {"aprovadas": {"sinais": 2, "ganhos": 1, "perdas": 1, "abertos": 0}, "testes": {"sinais": 0, "ganhos": 0, "perdas": 0, "abertos": 0}}
    assert r["ultimo"]["id"] == tarde and r["ultimo"]["direcao"] == "CALL" and r["ultimo"]["resultado"] == "ganho"


def test_sem_sinais_o_dia_fica_zerado(ambiente):
    r = pedir(f"{ambiente[2]}/api/sinais")[1]
    assert r["dia"] == {"aprovadas": {"sinais": 0, "ganhos": 0, "perdas": 0, "abertos": 0}, "testes": {"sinais": 0, "ganhos": 0, "perdas": 0, "abertos": 0}} and r["ultimo"] is None


def test_separa_testes_de_sombra_das_recomendacoes_e_do_placar(ambiente):
    d, _, base, _ = ambiente
    recomendado = registrar(d, "ETHUSDT|expiracao_fixa|5m|5m", pd.Timestamp("2026-11-16T13:55:00Z"))
    teste = registrar(d, "ETHUSDT|expiracao_fixa|5m|5m", pd.Timestamp("2026-11-16T13:56:00Z"), "PUT", tipo="sombra")

    _, r = pedir(f"{base}/api/sinais")

    assert [s["id"] for s in r["sinais"]] == [recomendado]
    assert [s["id"] for s in r["testes"]] == [teste]
    assert r["dia"] == {"aprovadas": {"sinais": 1, "ganhos": 0, "perdas": 0, "abertos": 1}, "testes": {"sinais": 1, "ganhos": 0, "perdas": 0, "abertos": 1}}


def test_publica_estudo_h1_m15_em_area_separada_do_hud(ambiente, monkeypatch):
    """Uma hipótese de prazo maior aparece como estudo, nunca como recomendação."""
    d, s, base, pasta = ambiente
    (pasta / "cenario.json").write_text(json.dumps({
        "estrategias": ["ETHUSDT|expiracao_fixa|5m|5m"],
        "estudos": [{"nome": "Fluxo H1 + pullback M15", "ativo": "EURUSD", "expiracao_min": 60, "janela_dias": 7}],
        "cenario": "estudo",
    }))
    from mneme.dados.armazem import ArmazemVelas
    import mneme.digitais.servidor_sinais as modulo

    indice = pd.date_range("2026-11-16T12:00:00Z", periods=121, freq="min")
    velas = pd.DataFrame({"abertura_em": indice, "abertura": 1.1, "maxima": 1.101, "minima": 1.099,
                          "fechamento": 1.1, "volume": 1.0, "volume_cotacao": 1.0, "volume_comprador": 0.5,
                          "recebido_em": indice + pd.Timedelta(minutes=1),
                          "origem": "teste", "negocios": 1})
    mercado = pasta / "mercado"
    ArmazemVelas(mercado).gravar("EURUSD", velas, AGORA.to_pydatetime())
    s.mercado = mercado

    def candidata(v):
        sinal = pd.Series(0, index=v.index, dtype=int)
        sinal.iloc[-1] = 1
        return sinal

    monkeypatch.setitem(modulo.SETUPS, "Fluxo H1 + pullback M15", candidata)
    status, r = pedir(f"{base}/api/sinais")

    assert status == 200 and r["sinais"] == []
    assert r["estudos"] == [{"id": "estudo|Fluxo H1 + pullback M15|EURUSD|2026-11-16T14:00:00+00:00",
                              "nome": "Fluxo H1 + pullback M15", "ativo": "EURUSD", "tempo_grafico": "15m",
                              "direcao": "CALL", "expiracao_min": 60, "entrada_em": "2026-11-16T14:01:00+00:00",
                              "decidido_em": "2026-11-16T14:00:00+00:00", "resultado": None,
                              "aviso": "Estudo em validação — não operar."}]
    assert r["estudos_monitorados"] == [{"nome": "Fluxo H1 + pullback M15", "ativo": "EURUSD", "tempo_grafico": "15m"}]


def test_explica_os_bloqueios_recentes_sem_chamar_teste_de_recomendacao(ambiente):
    d, _, base, _ = ambiente
    estrategia = "ETHUSDT|expiracao_fixa|5m|5m"
    registrar(d, estrategia, pd.Timestamp("2026-11-16T13:55:00Z"), tipo="sombra", motivos_recusa=("expectativa não positiva nesta modalidade",))
    registrar(d, estrategia, pd.Timestamp("2026-11-16T13:56:00Z"), tipo="sombra", motivos_recusa=("expectativa não positiva nesta modalidade", "15m: sem confluência suficiente"))

    _, r = pedir(f"{base}/api/sinais")

    assert r["bloqueios"] == [{"motivo": "expectativa não positiva nesta modalidade", "ocorrencias": 2}, {"motivo": "15m: sem confluência suficiente", "ocorrencias": 1}]


def test_historico_separa_categoria_e_mede_acerto_por_hora_de_brasilia(ambiente):
    d, _, base, _ = ambiente
    estrategia = "ETHUSDT|expiracao_fixa|5m|5m"
    ganho = registrar(d, estrategia, pd.Timestamp("2026-11-15T13:00:00Z"), tipo="sombra", payout=0.85)
    perda = registrar(d, estrategia, pd.Timestamp("2026-11-15T13:10:00Z"), tipo="sombra", payout=0.85)
    empate = registrar(d, estrategia, pd.Timestamp("2026-11-15T13:20:00Z"), tipo="sombra", payout=0.85)
    aprovado = registrar(d, estrategia, pd.Timestamp("2026-11-15T13:30:00Z"), tipo="operada", payout=0.90, tamanho=5.0)
    fim = {"preco_entrada": 1.0, "preco_saida": 1.0, "encerrado_por": "expiracao"}
    d.encerrar(ganho, {**fim, "resultado": "ganho", "pnl": 0.85}, AGORA)
    d.encerrar(perda, {**fim, "resultado": "perda", "pnl": -1.0}, AGORA)
    d.encerrar(empate, {**fim, "resultado": "empate", "pnl": 0.0}, AGORA)
    d.encerrar(aprovado, {**fim, "resultado": "ganho", "pnl": 0.90}, AGORA)

    status, r = pedir(f"{base}/api/historico")

    assert status == 200
    assert r["resumo"] == {"testes_demo": {"sinais": 3, "ganhos": 1, "perdas": 1, "empates": 1, "abertos": 0, "sem_preco": 0, "acerto": 0.5, "expectativa": -0.05},
                            "recomendacoes_paper": {"sinais": 1, "ganhos": 1, "perdas": 0, "empates": 0, "abertos": 0, "sem_preco": 0, "acerto": 1.0, "expectativa": 0.9}}
    assert r["grupos"] == [{"ativo": "ETHUSDT", "estrategia": estrategia, "hora_brasilia": 10, "categoria": "recomendacoes_paper", "sinais": 1, "ganhos": 1, "perdas": 0, "empates": 0, "abertos": 0, "sem_preco": 0, "acerto": 1.0, "expectativa": 0.9, "payout_medio": 0.9, "ponto_equilibrio": pytest.approx(1 / 1.9)},
                           {"ativo": "ETHUSDT", "estrategia": estrategia, "hora_brasilia": 10, "categoria": "testes_demo", "sinais": 3, "ganhos": 1, "perdas": 1, "empates": 1, "abertos": 0, "sem_preco": 0, "acerto": 0.5, "expectativa": -0.05, "payout_medio": 0.85, "ponto_equilibrio": pytest.approx(1 / 1.85)}]


def test_lista_as_paridades_configuradas_e_filtra_os_sinais_no_hud(ambiente):
    d, _, base, pasta = ambiente
    (pasta / "cenario.json").write_text(json.dumps({"estrategias": ["ETHUSDT|expiracao_fixa|5m|5m", "EURJPY|expiracao_fixa|5m|5m"], "cenario": "pares"}))
    registrar(d, "ETHUSDT|expiracao_fixa|5m|5m", pd.Timestamp("2026-11-16T13:55:00Z"))
    eur = registrar(d, "EURJPY|expiracao_fixa|5m|5m", pd.Timestamp("2026-11-16T13:55:00Z"), "PUT")

    status_pares, pares = pedir(f"{base}/api/pares")
    status_sinais, sinais = pedir(f"{base}/api/sinais?ativo=EUR/JPY")

    assert status_pares == 200 and pares["pares"] == [{"ativo": "ETHUSDT", "tempo_grafico": "5m"}, {"ativo": "EURJPY", "tempo_grafico": "5m"}]
    assert status_sinais == 200 and [s["id"] for s in sinais["sinais"]] == [eur]


def test_guarda_o_entrei_e_recusa_o_que_nao_e_valido(ambiente):
    d, _, base, pasta = ambiente
    eth = registrar(d, "ETHUSDT|expiracao_fixa|5m|5m", pd.Timestamp("2026-11-16T13:55:00Z"))
    assert pedir(f"{base}/api/sinais/entrada", corpo={"sinal_id": eth, "entrou": True, "payout": 0.88, "corretora": "quotex"})[0] == 200
    assert pedir(f"{base}/api/sinais/entrada", corpo={"sinal_id": eth, "entrou": True, "payout": 88})[0] == 400  # payout é fração
    assert pedir(f"{base}/api/sinais/entrada", corpo={"sinal_id": "nao-existe", "entrou": True, "payout": 0.8})[0] == 404
    assert pedir(f"{base}/api/sinais/entrada", chave="x" * 32, corpo={"sinal_id": eth, "entrou": False})[0] == 401
    linhas = sqlite3.connect(pasta / "entradas.db").execute("SELECT sinal_id, entrou, payout, corretora FROM entradas").fetchall()
    assert linhas == [(eth, 1, 0.88, "quotex")]


def test_nao_escreve_no_diario(ambiente):
    d, _, base, pasta = ambiente
    registrar(d, "ETHUSDT|expiracao_fixa|5m|5m", pd.Timestamp("2026-11-16T13:55:00Z"))
    d.con.commit()
    antes = (pasta / "diario.db").read_bytes()
    pedir(f"{base}/api/sinais")
    assert (pasta / "diario.db").read_bytes() == antes


def test_caminho_desconhecido_e_404(ambiente):
    _, _, base, _ = ambiente
    assert pedir(f"{base}/api/outra")[0] == 404


def test_leitura_do_grafico_pelo_servidor(tmp_path):
    import sys
    from pathlib import Path

    from mneme.dados.armazem import ArmazemVelas
    from mneme.laboratorio.confluencia import grade_de_sinais
    sys.path.insert(0, str(Path(__file__).parent))
    from test_e9_mapa import mercado

    v = mercado(n=6000)
    v.index = v.index + (pd.Timestamp("2026-11-10", tz="UTC") - v.index[0])
    tabela = v.reset_index(names="abertura_em").assign(recebido_em=lambda d: d["abertura_em"] + pd.Timedelta(minutes=1), origem="teste", negocios=10)
    armazem = ArmazemVelas(tmp_path / "mercado")
    armazem.gravar("ETHUSDT", tabela, pd.Timestamp("2026-12-01", tz="UTC").to_pydatetime())
    armazem.gravar("EURJPY", tabela, pd.Timestamp("2026-12-01", tz="UTC").to_pydatetime())
    (tmp_path / "modelos").mkdir()
    tecnicas = list(grade_de_sinais(v.head(3000), 5).columns)
    (tmp_path / "modelos" / "ETHUSDT_expiracao_fixa_5m_5m.json").write_text(json.dumps({"tecnicas": tecnicas, "pesos": [0.1] * len(tecnicas), "intercepto": 0.0, "corte": 0.02}))
    (tmp_path / "modelos" / "EURJPY_expiracao_fixa_5m_5m.json").write_text(json.dumps({"tecnicas": tecnicas, "pesos": [0.1] * len(tecnicas), "intercepto": 0.0, "corte": 0.02}))
    cenario = tmp_path / "cenario.json"
    cenario.write_text(json.dumps({"estrategias": ["ETHUSDT|expiracao_fixa|5m|5m", "EURJPY|expiracao_fixa|5m|5m"], "cenario": "pares em M5"}))
    Diario(tmp_path / "diario.db")
    agora = v.index[-1] + pd.Timedelta(minutes=1, seconds=5)
    s = Servidor(tmp_path / "diario.db", cenario, tmp_path / "entradas.db", CHAVE, relogio=lambda: agora.to_pydatetime(),
                 mercado=tmp_path / "mercado", modelos=tmp_path / "modelos")
    http = criar_servidor(s, "127.0.0.1", 0)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    try:
        status, r = pedir(f"http://127.0.0.1:{http.server_address[1]}/api/leitura")
        status_par, r_par = pedir(f"http://127.0.0.1:{http.server_address[1]}/api/leitura?ativo=EUR/JPY")
    finally:
        http.shutdown()
    assert status == 200 and r["ativo"] == "ETHUSDT" and len(r["velas"]) > 10 and r["previsao"]["cone"]
    assert status_par == 200 and r_par["ativo"] == "EURJPY" and len(r_par["velas"]) > 10
    assert s.leitura() is s.leitura()  # cache: o mesmo minuto não recalcula
