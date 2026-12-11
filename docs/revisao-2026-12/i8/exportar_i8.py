"""I8: exporta, so lendo, o que a sombra Forex e o diario do motor ja registraram. Escreve so na saida padrao.

Uso (num conteiner do motor, com o script pela entrada padrao):
    python -B - sombra    -> uma linha por (sinal, carteira) da tabela sinais_forex_sombra, com a decisao do motor
                             e a procedencia da vela de entrada e da ultima vela do prazo
    python -B - decisoes  -> todas as decisoes de Forex e ouro do diario, entrem ou nao na sombra

Garantias:
- O diario e aberto com `mode=ro` (o SQLite recusa qualquer escrita) e `PRAGMA query_only` (segunda trava).
- Arquivo inexistente: para antes de abrir; `mode=ro` tambem nunca cria arquivo.
- Nenhum arquivo temporario: o CSV vai direto para a saida padrao. `-B` impede gravar cache .pyc.
- Nao importa nada do MNEME: o resultado nao depende da versao do codigo instalada no conteiner.
- Todas as colunas das duas tabelas saem, inclusive as que este script nao conhece; as esperadas sao conferidas.
- Os parquet de velas so sao lidos. Cada procedencia diz o seu estado: ok, sem_arquivo, sem_vela ou fora_do_minuto.
- Para com codigo 2 em: tabela ou coluna ausente, juncao que duplica linhas, horario sem fuso no diario,
  indice de vela fora do padrao UTC e vela repetida no armazem.
"""

import csv
import json
import os
import sqlite3
import sys

import pandas as pd

DIARIO = os.environ.get("I8_DIARIO", "/dados/operacao/diario.db")  # variavel so para o teste local
MERCADO = os.environ.get("I8_MERCADO", "/dados/mercado")
UM_MINUTO = pd.Timedelta(minutes=1)

ESPERADAS_SOMBRA = ["chave", "carteira", "ativo", "timeframe", "modalidade", "direcao", "direcao_usd", "entrada_em",
                    "expira_em", "payout", "tendencia_h1", "preco_vs_ema_pct", "inclinacao_ema_pct", "indicadores",
                    "exposicao_usd", "inverteu_60m", "filtro", "motivo_bloqueio", "situacao", "resultado", "pnl",
                    "preco_entrada", "preco_saida", "motivo_saida", "encerrado_em"]
ESPERADAS_DECISAO = ["chave", "estrategia", "mercado", "ativo", "modalidade", "vela", "decidido_em", "latencia_s", "dia",
                     "direcao", "forca", "expectativa", "evidencia", "motivo", "motivos_recusa", "contexto", "sinal",
                     "explicacao", "tipo", "tamanho", "situacao", "resultado", "pnl", "preco_entrada", "preco_saida",
                     "encerrado_por", "encerrado_em", "dia_encerramento"]


def parar(mensagem):
    sys.stderr.write("I8 PAROU: " + mensagem + "\n")
    sys.exit(2)


def abrir():
    if not os.path.isfile(DIARIO):
        parar("diario nao encontrado em " + DIARIO)
    con = sqlite3.connect("file:" + DIARIO + "?mode=ro", uri=True, timeout=10)
    con.execute("PRAGMA query_only = ON")
    con.row_factory = sqlite3.Row
    return con


def colunas(con, tabela, esperadas):
    """Todas as colunas da tabela, na ordem do banco. Para se faltar alguma esperada."""
    existentes = [r["name"] for r in con.execute("PRAGMA table_info(" + tabela + ")")]
    if not existentes:
        parar("a tabela " + tabela + " nao existe no diario")
    faltando = [c for c in esperadas if c not in existentes]
    if faltando:
        parar("colunas ausentes em " + tabela + ": " + ", ".join(faltando))
    return existentes


def instante_utc(texto, campo, chave):
    """Horario do diario em UTC. Horario sem fuso para: nao ha como saber a que fuso ele se refere."""
    t = pd.Timestamp(texto)
    if t.tzinfo is None:
        parar("horario sem fuso em " + campo + " (chave " + str(chave) + "): " + str(texto))
    return t.tz_convert("UTC")


def velas_do_dia(cache, ativo, dia):
    chave = (ativo, dia)
    if chave not in cache:
        arquivo = os.path.join(MERCADO, "velas_1m", ativo, dia + ".parquet")
        if not os.path.isfile(arquivo):
            cache[chave] = None
        else:
            v = pd.read_parquet(arquivo)
            tipo = v["abertura_em"].dtype
            if getattr(tipo, "tz", None) is None or str(tipo.tz) != "UTC":
                parar("abertura_em fora do padrao UTC em " + arquivo + ": " + str(tipo))
            cache[chave] = v.set_index("abertura_em")
    return cache[chave]


def procedencia(cache, ativo, minuto):
    """Origem, lado e chegada da vela de 1 minuto usada na liquidacao, com o estado da busca."""
    vazio = {"origem": "", "lado": "", "recebido_em": "", "abertura": "", "fechamento": ""}
    if minuto != minuto.floor("min"):
        return {"estado": "fora_do_minuto", **vazio}
    v = velas_do_dia(cache, ativo, minuto.strftime("%Y-%m-%d"))
    if v is None:
        return {"estado": "sem_arquivo", **vazio}
    if minuto not in v.index:
        return {"estado": "sem_vela", **vazio}
    linha = v.loc[minuto]
    if isinstance(linha, pd.DataFrame):
        parar("vela repetida no armazem: " + ativo + " " + str(minuto))
    recebido = linha.get("recebido_em")
    return {"estado": "ok", "origem": linha.get("origem", "") or "", "lado": linha.get("lado", "") or "",
            "recebido_em": "" if recebido is None or pd.isna(recebido) else pd.Timestamp(recebido).isoformat(),
            "abertura": linha["abertura"], "fechamento": linha["fechamento"]}


def sombra(con, saida):
    cs = colunas(con, "sinais_forex_sombra", ESPERADAS_SOMBRA)
    cd = colunas(con, "decisoes", ESPERADAS_DECISAO)
    linhas = con.execute(
        "SELECT " + ", ".join("s." + c for c in cs) + ", d.chave IS NOT NULL AS tem_decisao, "
        + ", ".join("d." + c + " AS decisao_" + c for c in cd if c != "chave")
        + " FROM sinais_forex_sombra s LEFT JOIN decisoes d ON d.chave = s.chave ORDER BY s.entrada_em, s.chave, s.carteira"
    ).fetchall()
    total = con.execute("SELECT COUNT(*) FROM sinais_forex_sombra").fetchone()[0]
    if len(linhas) != total:
        parar("a juncao com decisoes mudou o numero de linhas: %d contra %d (rode de novo)" % (len(linhas), total))
    cache = {}
    estados = {}
    cabecalho = None
    escritor = csv.writer(saida, lineterminator="\n")
    for l in linhas:
        registro = dict(l)
        entrada = instante_utc(registro["entrada_em"], "entrada_em", registro["chave"])
        ultima = instante_utc(registro["expira_em"], "expira_em", registro["chave"]) - UM_MINUTO
        for nome, minuto in (("vela_entrada", entrada), ("vela_saida", ultima)):
            p = procedencia(cache, registro["ativo"], minuto)
            estados[nome + ":" + p["estado"]] = estados.get(nome + ":" + p["estado"], 0) + 1
            for campo, valor in p.items():
                registro[nome + "_" + campo] = valor
        if cabecalho is None:
            cabecalho = list(registro)
            escritor.writerow(cabecalho)
        escritor.writerow([registro[c] for c in cabecalho])
    sys.stderr.write("I8 sombra: %d linhas, %d sinais distintos, %d colunas da tabela; procedencia: %s\n"
                     % (total, len({l["chave"] for l in linhas}), len(cs), json.dumps(estados, sort_keys=True)))


def decisoes(con, saida):
    cd = colunas(con, "decisoes", ESPERADAS_DECISAO)
    linhas = con.execute("SELECT " + ", ".join(cd)
                         + " FROM decisoes WHERE mercado IN ('forex', 'ouro') ORDER BY decidido_em, chave").fetchall()
    escritor = csv.writer(saida, lineterminator="\n")
    escritor.writerow(cd)
    for l in linhas:
        escritor.writerow([l[c] for c in cd])
    mercados = con.execute("SELECT mercado, COUNT(*) AS n FROM decisoes GROUP BY mercado ORDER BY mercado").fetchall()
    sys.stderr.write("I8 decisoes: %d de forex e ouro, %d colunas; por mercado no diario inteiro: %s\n"
                     % (len(linhas), len(cd), json.dumps({m["mercado"]: m["n"] for m in mercados})))


def main():
    modo = sys.argv[1] if len(sys.argv) > 1 else ""
    if modo not in ("sombra", "decisoes"):
        parar("informe o modo: sombra ou decisoes")
    con = abrir()
    try:
        saida = open(sys.stdout.fileno(), "w", encoding="utf-8", newline="", closefd=False)
        (sombra if modo == "sombra" else decisoes)(con, saida)
        saida.flush()
    finally:
        con.close()


main()
