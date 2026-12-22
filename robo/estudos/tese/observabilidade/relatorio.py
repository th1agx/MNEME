"""Observabilidade da IA no estudo D1: formato, erros, sentido trocado, tokens, tempo e decisões. Só lê o banco.

    uv run python estudos/tese/observabilidade/relatorio.py            # tabelas em Markdown
    uv run python estudos/tese/observabilidade/relatorio.py --json     # os mesmos números, para outro programa

Perguntas que responde: a IA termina as respostas? Quando erra, em quê? Lê as técnicas com o sentido certo? Quanto tempo e quantos tokens
gasta, e em que etapa? O que decide? Nada aqui diz se a decisão foi boa: o resultado de mercado não é lido nem calculado.

`None` é lacuna (o dado não existe no banco) e aparece como "sem dado". Zero só aparece quando foi medido.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import median

if __name__ == "__main__":
    sys.path[0] = str(Path(__file__).resolve().parents[1])
    sys.path.insert(1, str(Path(__file__).resolve().parents[3]))

from debate.banco import ORIGENS, PASTA, Banco  # noqa: E402
from debate.dossie import Dossie  # noqa: E402
from debate.leituras import do_braco  # noqa: E402

BRACOS = ("debate", "unico", "regra")
NAO_SE_APLICA = "não se aplica"
ETAPAS = ("bull", "bear", "juiz", "unico", "correção", "total")
DA_LLM = ("validas", "sem_resposta", "cortes", "correcoes", "primeiros_erros", "erros_finais", "trocas_texto", "trocas_declaradas", "lado_inventado",
          "argumentos_retirados", "leitura_nao_contada", "tokens", "tokens_lidos", "tempo")
# começo da mensagem gravada por `debate.conferir` -> tipo estável, sem ids nem planos
TIPOS = (
    ("resposta cortada ou fora do formato", "leitura: resposta cortada ou fora do formato"), ("contexto ou direção fora do formato", "leitura: contexto ou direção fora do formato"),
    ("só cita evidência que não existe", "leitura: só cita evidência que não existe"), ("sentido técnico trocado", "leitura: sentido técnico trocado"),
    ("decisão fora da lista", "operação: decisão fora da lista"), ("horizonte fora da lista", "operação: horizonte fora da lista"), ("o gatilho de", "operação: gatilho só cita sinal contrário"),
)


def tipo_do_erro(texto: str) -> str:
    for comeco, tipo in TIPOS:
        if texto.startswith(comeco):
            return tipo
    if texto.startswith("decisão"):
        for parte, tipo in (("sem um plano válido", "sem plano válido"), ("lado contrário", "plano do lado contrário"), ("contra a própria direção", "contra a própria direção de 1 hora")):
            if parte in texto:
                return f"operação: {tipo}"
    return "não classificado"


def _faixa(valores: list) -> dict | None:
    v = [float(x) for x in valores if x is not None]
    return {"n": len(v), "mediana": round(median(v), 1), "maximo": round(max(v), 1)} if v else None


def _soma_medida(chamadas: list[dict], campo: str) -> float | None:
    """Soma só quando toda chamada foi medida. O cliente grava 0 token quando o Ollama não informa, então 0 é lacuna."""
    v = [c.get(campo) for c in chamadas]
    return sum(v) if v and all(v) else None


def _contar(valores) -> dict:
    return dict(sorted(Counter(valores).items(), key=lambda x: (-x[1], x[0])))


def _tempos(lidas: list[dict]) -> dict | None:
    t: dict[str, list] = {}
    for r in lidas:
        chamadas = r.get("chamadas") or {}
        for etapa, lista in chamadas.items():
            for i, c in enumerate(lista):
                t.setdefault(etapa if i == 0 else "correção", []).append(c.get("segundos"))
        if chamadas:
            t.setdefault("total", []).append(_soma_medida([c for lista in chamadas.values() for c in lista], "segundos"))
    return {e: f for e in sorted(t, key=lambda e: ETAPAS.index(e) if e in ETAPAS else -1) if (f := _faixa(t[e]))} or None


def _leituras(pares: list[tuple[Dossie, dict]]) -> dict:
    """Usa a contagem do próprio estudo. Campo que a versão do texto ainda não pedia vira lacuna."""
    textos, declaradas, inventadas, retirados, falhas = [], [], 0, [], 0
    for d, r in pares:
        try:
            x = do_braco(d, r)
        except (KeyError, TypeError, AttributeError):
            falhas += 1
            continue
        textos.append(x["texto"])
        primeiras = [(c[0].get("dados") or {}) for k, c in (r.get("chamadas") or {}).items() if k in ("juiz", "unico") and c]
        if any("interpretacao" in p for p in primeiras):
            declaradas.append(x)
            inventadas += len(x["lado_inventado"])
        if any("invertidos" in (r.get(q) or {}) for q in ("bull", "bear")):
            retirados.append(x["retirados"])
    return {"trocas_texto": {"trocadas": sum(y["trocada"] for t in textos for y in t), "mencoes": sum(map(len, textos)), "casos": sum(any(y["trocada"] for y in t) for t in textos)} if textos else None,
            "trocas_declaradas": {"trocadas": sum(len(x["declaradas_trocadas"]) for x in declaradas), "declaradas": sum(x["declaradas"] for x in declaradas), "respostas": len(declaradas)} if declaradas else None,
            "lado_inventado": inventadas if declaradas else None, "argumentos_retirados": sum(retirados) if retirados else None, "leitura_nao_contada": falhas}


def medir_braco(braco: str, pares: list[tuple[Dossie, dict | None]]) -> dict:
    """Um braço numa origem e versão. `pares` traz o dossiê e a resposta, ou None quando o registro está ilegível."""
    lidos = [(d, r) for d, r in pares if r is not None and isinstance(r.get("final"), dict)]
    lidas = [r for _, r in lidos]
    finais = [r["final"] for r in lidas]
    s = {"respostas": len(pares), "ilegiveis": len(pares) - len(lidas)} | {k: None for k in (*DA_LLM, "direcao_1h", "decisao")}
    if finais:
        s |= {k: _contar(f.get(k) or "sem dado" for f in finais) for k in ("direcao_1h", "decisao")}
    if braco == "regra":
        return s | {k: NAO_SE_APLICA for k in DA_LLM}
    if not lidas:
        return s
    chamadas = [[c for lista in (r.get("chamadas") or {}).values() for c in lista] for r in lidas]
    defesas = [lista for r in lidas for k, lista in (r.get("chamadas") or {}).items() if k in ("bull", "bear") and lista and lista[0].get("dados") is None]
    s |= {"validas": sum(not f.get("erros") and not f.get("sem_resposta") for f in finais), "sem_resposta": sum(bool(f.get("sem_resposta")) for f in finais),
          "cortes": sum(bool(c.get("cortada")) for lista in chamadas for c in lista), "correcoes": sum(r.get("correcoes") or 0 for r in lidas),
          "primeiros_erros": _contar([tipo_do_erro(f["primeiro_erro"]) for f in finais if f.get("primeiro_erro")] + ["defesa: cortada ou fora do formato"] * len(defesas)),
          "erros_finais": _contar(tipo_do_erro(e) for f in finais for e in f.get("erros") or []),
          "tokens": _faixa([_soma_medida(x, "tokens") for x in chamadas]), "tokens_lidos": _faixa([_soma_medida(x, "tokens_lidos") for x in chamadas]), "tempo": _tempos(lidas)}
    s |= _leituras(lidos)
    if braco == "unico":
        s["argumentos_retirados"] = NAO_SE_APLICA
    return s


def _ler(texto: str) -> dict | None:
    try:
        x = json.loads(texto)
    except json.JSONDecodeError:
        return None
    return x if isinstance(x, dict) else None


def medir(banco: Banco) -> dict[str, dict]:
    """Números por "origem versão" e braço. As três tabelas são lidas no mesmo instante, porque um ensaio pode estar gravando."""
    banco.con.execute("BEGIN")
    try:
        casos = banco.con.execute("SELECT id, origem, dossie FROM casos ORDER BY origem, id").fetchall()
        respostas = banco.con.execute("SELECT caso, braco, dados FROM respostas").fetchall()
        prontos = {l["caso"] for l in banco.con.execute("SELECT DISTINCT caso FROM etapas WHERE etapa = 'pronto'")}
    finally:
        banco.con.rollback()
    por_caso: dict[str, dict] = {}
    for l in respostas:
        por_caso.setdefault(l["caso"], {})[l["braco"]] = _ler(l["dados"])
    grupos: dict[str, list] = {}
    for l in casos:
        bruto = json.loads(l["dossie"])
        nome = f"{l['origem']} " + (f"v{bruto['versao']}" if "versao" in bruto else "sem versão")
        grupos.setdefault(nome, []).append((l["id"], Dossie(**bruto)))
    return {nome: {"casos": len(lista), "prontos": sum(c in prontos for c, _ in lista),
                   "bracos": {b: medir_braco(b, [(d, por_caso[c][b]) for c, d in lista if b in por_caso.get(c, {})]) for b in BRACOS}} for nome, lista in grupos.items()}


def eventos(banco: Banco) -> dict[str, dict]:
    """Pausas e falhas registradas. A falha da trilha ao vivo não tem caso, então a origem sai do começo da chave."""
    saida: dict[str, dict] = {}
    for l in banco.con.execute("SELECT substr(caso, 1, instr(caso, '|') - 1) AS origem, etapa, COUNT(*) AS n FROM etapas WHERE etapa IN ('pausa', 'falha') GROUP BY 1, 2 ORDER BY 1, 2"):
        saida.setdefault(l["origem"], {})[l["etapa"]] = l["n"]
    return saida


# ---------- texto ----------


def _numero(x: float) -> str:
    return f"{x:,.1f}".rstrip("0").rstrip(".").replace(",", "\0").replace(".", ",").replace("\0", ".")


def _celula(x, forma=str) -> str:
    return "sem dado" if x is None else x if x == NAO_SE_APLICA else forma(x)


def _lista(x: dict) -> str:
    return "; ".join(f"{k} {n}" for k, n in x.items()) or "nenhum"


def _faixa_texto(unidade: str = ""):
    return lambda f: f"{_numero(f['mediana'])}{unidade} (máx. {_numero(f['maximo'])}{unidade}; n={f['n']})"


def _linhas_do_grupo(m: dict) -> list[str]:
    b, casos = [m["bracos"][x] for x in BRACOS], m["casos"]
    linha = lambda nome, campo, forma=str: f"| {nome} | " + " | ".join(_celula(x[campo], forma) for x in b) + " |"
    de = lambda x: lambda v: f"{v} de {x['respostas'] - x['ilegiveis']}"
    saida = ["| | Debate | Chamada única | Regra |", "|---|---|---|---|",
             "| Respostas gravadas | " + " | ".join(f"{x['respostas']} de {casos}" for x in b) + " |",
             "| Válidas no fim | " + " | ".join(_celula(x["validas"], de(x)) for x in b) + " |",
             linha("Sem resposta no fim", "sem_resposta"), linha("Chamadas cortadas no teto", "cortes"), linha("Correções pedidas", "correcoes"),
             linha("Erros antes da correção", "primeiros_erros", _lista), linha("Erros que ficaram", "erros_finais", _lista),
             linha("Sentido trocado no texto livre", "trocas_texto", lambda t: f"{t['trocadas']} de {t['mencoes']} menções, em {t['casos']} casos"),
             linha("Sentido trocado declarado, antes da correção", "trocas_declaradas", lambda t: f"{t['trocadas']} de {t['declaradas']} (respostas lidas: {t['respostas']})"),
             linha("Deu lado a evidência sem direção", "lado_inventado"), linha("Argumentos retirados antes do Juiz", "argumentos_retirados"),
             linha("Tokens de saída por caso, mediana", "tokens", _faixa_texto()), linha("Tokens lidos por caso, mediana", "tokens_lidos", _faixa_texto()),
             linha("Direção de 1 h", "direcao_1h", _lista), linha("Decisão", "decisao", _lista)]
    if any(x["ilegiveis"] for x in b):
        saida.append(linha("Registros ilegíveis", "ilegiveis"))
    if any(x["leitura_nao_contada"] not in (None, 0, NAO_SE_APLICA) for x in b):
        saida.append(linha("Respostas em que a troca não pôde ser contada", "leitura_nao_contada"))
    saida += ["", "| Tempo por etapa | Mediana | Máximo | n |", "|---|---|---|---|"]
    for nome, rotulo in (("debate", "Debate"), ("unico", "Chamada única")):
        for etapa, f in (m["bracos"][nome]["tempo"] or {}).items():
            saida.append(f"| {rotulo}: {'resposta' if etapa == 'unico' else etapa} | {_numero(f['mediana'])} s | {_numero(f['maximo'])} s | {f['n']} |")
        if not m["bracos"][nome]["tempo"]:
            saida.append(f"| {rotulo} | sem dado | sem dado | 0 |")
    return saida


def texto(banco: Banco) -> str:
    m, ev = medir(banco), eventos(banco)
    saida = ["# Observabilidade da IA no estudo D1", "", "Só formato, leitura, custo e decisões. Nenhum resultado de mercado é lido ou calculado.",
             "\"sem dado\" é lacuna, não zero. O tempo é o da chamada à LLM, sem a espera pelo gravador."]
    for origem in ORIGENS:
        grupos = [k for k in m if k.split(" ", 1)[0] == origem]
        registro = _lista(ev[origem]) if origem in ev else "nenhuma"
        if not grupos:
            saida += ["", f"{origem}: nenhum caso. Pausas e falhas: {registro}."]
        for k in grupos:
            x = m[k]
            aberto = "" if x["prontos"] == x["casos"] else " **Ainda incompleto: os números abaixo são parciais.**"
            saida += ["", f"## {k}", "", f"Casos terminados: {x['prontos']} de {x['casos']} iniciados. Pausas e falhas na origem: {registro}.{aberto}", "", *_linhas_do_grupo(x)]
    return "\n".join(saida)


def main() -> None:
    p = argparse.ArgumentParser(description="Observabilidade da IA no estudo D1, só leitura.")
    p.add_argument("--banco", type=Path, default=PASTA / "debate.db")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    if not a.banco.exists():
        raise SystemExit(f"Banco não encontrado: {a.banco}")
    banco = Banco(a.banco, so_leitura=True)
    print(json.dumps({"grupos": medir(banco), "eventos": eventos(banco)}, ensure_ascii=False, indent=1) if a.json else texto(banco))


if __name__ == "__main__":
    main()
