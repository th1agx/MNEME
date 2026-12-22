"""Painel da tendência de 4 h em simulado: uma página só, sem servidor e sem nada externo. Cores e fonte de docs/design.md."""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

import pandas as pd

BRASILIA = "America/Sao_Paulo"
NOMES = {"BTCUSDT": "Bitcoin", "ETHUSDT": "Ethereum", "SOLUSDT": "Solana"}
MOTIVOS = {"sinal": "A tendência virou", "stop": "Bateu no stop"}
ULTIMAS = 60


def _num(v: float, casas: int = 2) -> str:
    return f"{v:,.{casas}f}".replace(",", "x").replace(".", ",").replace("x", ".")


def _sinal(v: float, casas: int = 2) -> str:
    v = round(v, casas) + 0.0
    return ("+" if v > 0 else "−" if v < 0 else "") + _num(abs(v), casas)


def _cor(v: float) -> str:
    return "alta" if round(v, 2) > 0 else "baixa" if round(v, 2) < 0 else ""


def _preco(v: float) -> str:
    return _num(v, 2)


def _hora(t, formato: str = "%d/%m %H:%M") -> str:
    return pd.Timestamp(t).tz_convert(BRASILIA).strftime(formato)


def _lado(l: int) -> str:
    return '<span class="alta">Comprado</span>' if l > 0 else '<span class="baixa">Vendido</span>'


def _tabela(cabecas: list[tuple[str, bool]], linhas: list[list[str]], legenda: str) -> str:
    th = "".join(f'<th scope="col"{" class=n" if n else ""}>{escape(c)}</th>' for c, n in cabecas)
    tr = "".join("<tr>" + "".join(f'<td{" class=n" if n else ""}>{v}</td>' for v, (_, n) in zip(l, cabecas)) + "</tr>" for l in linhas)
    return f'<div class="rola" tabindex="0" role="region" aria-label="{escape(legenda)}"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


def _situacao(reg: dict, estado: dict, agora: pd.Timestamp) -> tuple[str, str]:
    inicio, exame = pd.Timestamp(reg["inicio"]), _hora(reg["exame"], "%d/%m/%Y")
    if estado["estado"] == "morreu":
        return "Morreu", f"Parou em {_hora(estado['quando'], '%d/%m/%Y às %H:%M')}: {estado['motivo']}. Não abre mais nada."
    if estado["estado"] == "decisao_do_dono":
        return "Chegou ao exame no lucro", "O teste acabou. Agora você decide o próximo passo. Lucro em seis meses ainda pode ser sorte."
    if agora < inicio:
        return "Aguardando o início", f"Começa em {_hora(inicio, '%d/%m/%Y às %H:%M')}, sem nada comprado."
    return "Continua", f"Vai até {exame} (faltam {estado['dias_restantes']} dias). Morre antes se cair {_num(100 * reg['queda_maxima'], 0)}% desde o topo."


def _pontos(saldo: pd.Series, base: float) -> list[list[float]]:
    s = saldo if len(saldo) <= 1500 else saldo.iloc[:: len(saldo) // 1500 + 1]
    if len(saldo) and s.index[-1] != saldo.index[-1]:
        s = pd.concat([s, saldo.iloc[-1:]])
    return [[int(t.timestamp()), round(base * (1 + float(v)), 2)] for t, v in s.items()]


def escrever(destino: Path, reg: dict, res: dict, precos: dict[str, float], estado: dict, divergencias: int, agora: pd.Timestamp) -> None:
    base = reg["saldo_ficticio_usd"]
    principal, spot = res["principal"], res["spot"]
    por_perna = base / principal.pernas
    valor = {k: base * (1 + (float(r.saldo.iloc[-1]) if len(r.saldo) else 0.0)) for k, r in res.items()}
    ops = principal.operacoes
    abertas, fechadas = ops[ops["aberta"].astype(bool)], ops[~ops["aberta"].astype(bool)]
    ganho = valor["principal"] - base
    titulo, texto = _situacao(reg, estado, agora)
    uso = min(1.0, estado["queda_atual"] / reg["queda_maxima"])

    dias = lambda j: f"{j * 4 // 24} dias"  # noqa: E731
    t_abertas = _tabela(
        [("Moeda", 0), ("Posição", 0), ("Tendência de", 0), ("Entrou em", 0), ("Preço de entrada", 1), ("Preço agora", 1), ("Stop", 1), ("Resultado (US$)", 1)],
        [[NOMES[o.par], _lado(o.lado), dias(o.janela), _hora(o.entrada_em), _preco(o.entrada), _preco(precos[o.par]), _preco(o.stop),
          f'<span class="{_cor(por_perna * o.retorno)}">{_sinal(por_perna * o.retorno)}</span>'] for o in abertas.sort_values("entrada_em", ascending=False).itertuples()],
        "Posições abertas") if len(abertas) else '<p class="vazio">Nada aberto agora. O robô entra quando a tendência de uma moeda virar. Isso costuma acontecer de 1 a 3 vezes por dia.</p>'
    ultimas = fechadas.sort_values("saida_em", ascending=False)
    t_fechadas = _tabela(
        [("Moeda", 0), ("Posição", 0), ("Tendência de", 0), ("Entrou em", 0), ("Saiu em", 0), ("Por que saiu", 0), ("Entrada", 1), ("Saída", 1), ("Resultado (US$)", 1)],
        [[NOMES[o.par], _lado(o.lado), dias(o.janela), _hora(o.entrada_em), _hora(o.saida_em), MOTIVOS[o.motivo], _preco(o.entrada), _preco(o.saida),
          f'<span class="{_cor(por_perna * o.retorno)}">{_sinal(por_perna * o.retorno)}</span>'] for o in ultimas.head(ULTIMAS).itertuples()],
        "Operações encerradas") if len(fechadas) else '<p class="vazio">Nenhuma operação encerrada ainda.</p>'
    n, certas = len(fechadas), int((fechadas["retorno"] > 0).sum())
    resumo = f"{n} encerradas, {certas} no lucro ({_num(100 * certas / n, 0)}%)." if n else ""
    if n > ULTIMAS:
        resumo += f" Aqui aparecem as {ULTIMAS} mais recentes."
    aviso = (f'<p class="aviso" role="alert">{divergencias} operações mudaram depois de anotadas, porque a corretora corrigiu o preço. O diário guarda o valor antigo e o novo.</p>'
             if divergencias else "")
    dados = json.dumps({"p": _pontos(principal.saldo, base), "base": base, "gerado": int(agora.timestamp())})

    html = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="300">
<title>Tendência de 4 horas, simulado</title>
<style>
:root{{--bg:#0b0e11;--panel:#161a1e;--raise:#1e2329;--line:#2b3139;--text:#eaecef;--muted:#848e9c;--up:#0ecb81;--down:#f6465d;--warn:#f0b90b;color-scheme:dark}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--text);font:14px/1.5 "IBM Plex Sans",system-ui,sans-serif;font-variant-numeric:tabular-nums}}
main{{max-width:1120px;margin:0 auto;padding:4px;display:grid;gap:4px;grid-template-columns:minmax(0,1fr) minmax(0,1fr)}}
section,header{{background:var(--panel);border-radius:4px;padding:16px;min-width:0}}
header,.toda{{grid-column:1/-1}}
header{{display:flex;flex-wrap:wrap;gap:4px 16px;align-items:baseline;justify-content:space-between}}
h1{{font-size:16px;font-weight:500;margin:0}} h2{{font-size:14px;font-weight:500;margin:0 0 8px}} p{{margin:0;max-width:75ch}}
.muted,.vazio,.nota{{color:var(--muted)}} .nota{{margin-top:8px}}
.selo{{color:var(--warn)}} .alta{{color:var(--up)}} .baixa{{color:var(--down)}} .aviso{{grid-column:1/-1;max-width:none;color:var(--warn);padding:12px 16px;background:var(--panel);border-radius:4px}}
.saldo{{font-size:32px;line-height:1.2;font-weight:500}}
.barra{{height:6px;border-radius:3px;background:var(--line);margin:12px 0 4px;overflow:hidden}} .barra i{{display:block;height:100%;background:var(--warn)}}
.rola{{overflow-x:auto}} .rola:focus-visible{{outline:2px solid var(--warn);outline-offset:2px}}
table{{border-collapse:collapse;width:100%;font-size:12px}} th{{color:var(--muted);font-weight:400;text-align:left}}
th,td{{padding:6px 16px 6px 0;white-space:nowrap;border-bottom:1px solid var(--line)}} .n{{text-align:right}} th:last-child,td:last-child{{padding-right:0}} tbody tr:last-child td{{border-bottom:0}}
#g{{position:relative;height:220px}} #g svg{{display:block;width:100%;height:100%}} #dica{{position:absolute;top:0;pointer-events:none;background:var(--raise);border-radius:4px;padding:4px 8px;font-size:12px;white-space:nowrap}}
@media(max-width:720px){{main{{grid-template-columns:minmax(0,1fr)}}}}
</style></head><body><main>
<header><h1>Tendência de 4 horas: Bitcoin, Ethereum e Solana</h1><p><span class="selo">Simulado, sem dinheiro real.</span> <span class="muted">Atualizado em {_hora(agora, '%d/%m/%Y às %H:%M')}</span></p></header>
<p class="aviso" id="velho" role="alert" hidden>Este painel está parado há mais de 2 horas. O computador pode ter ficado desligado ou sem internet. Ao voltar, o robô refaz o que perdeu e marca como atrasado.</p>{aviso}
<section><h2>Saldo de teste</h2><div class="saldo">US$ {_num(valor['principal'])}</div>
<p><span class="{_cor(ganho)}">{_sinal(ganho)} ({_sinal(100 * ganho / base)}%)</span> <span class="muted">sobre os US$ {_num(base)} do começo</span></p>
<p class="nota">Já desconta taxa, diferença de preço e o custo de manter a posição.</p></section>
<section><h2>{titulo}</h2><p>{escape(texto)}</p>
<div class="barra" role="img" aria-label="Queda atual de {_num(100 * estado['queda_atual'])}% de um limite de {_num(100 * reg['queda_maxima'], 0)}%"><i style="width:{100 * uso:.1f}%"></i></div>
<p class="muted">Queda desde o topo: {_num(100 * estado['queda_atual'])}% de {_num(100 * reg['queda_maxima'], 0)}% permitidos</p></section>
<section class="toda"><h2>Saldo ao longo do teste (US$)</h2><div id="g"><p class="vazio" id="sem">O gráfico aparece depois das primeiras horas de teste.</p></div></section>
<section class="toda"><h2>Abertas agora</h2>{t_abertas}</section>
<section class="toda"><h2>Encerradas</h2>{f'<p class="muted" style="margin-bottom:8px">{resumo}</p>' if resumo else ''}{t_fechadas}</section>
<section><h2>O que é normal ver aqui</h2><p>No histórico, só 3 de cada 10 operações deram lucro, mas cada lucro foi cerca de 3 vezes maior que cada perda. Vários prejuízos seguidos são esperados. O que conta é o saldo.</p></section>
<section><h2>Se só comprasse, sem vender</h2><p>US$ {_num(valor['spot'])} <span class="{_cor(valor['spot'] - base)}">({_sinal(100 * (valor['spot'] / base - 1))}%)</span></p>
<p class="nota">Só para comparar, com a taxa do mercado à vista. Não decide nada.</p></section>
</main><script>
const D={dados};
if(Date.now()/1000-D.gerado>7200)document.getElementById('velho').hidden=false;
const g=document.getElementById('g'),P=D.p;
if(P.length>2){{
 document.getElementById('sem').remove();
 const f=v=>v.toLocaleString('pt-BR',{{minimumFractionDigits:2,maximumFractionDigits:2}}),q=t=>new Date(t*1000).toLocaleString('pt-BR',{{timeZone:'America/Sao_Paulo',day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}});
 const desenhar=()=>{{
  const W=g.clientWidth,H=220,e=64,b=24,t0=P[0][0],t1=P[P.length-1][0],vs=P.map(p=>p[1]).concat(D.base);
  let a=Math.min(...vs),z=Math.max(...vs);const m=Math.max((z-a)*.1,D.base*.002);a-=m;z+=m;
  const x=t=>e+(W-e-8)*(t-t0)/(t1-t0),y=v=>8+(H-b-8)*(z-v)/(z-a);
  const marcas=[0,1,2,3].map(i=>a+(z-a)*(i+.5)/4);
  g.innerHTML=`<svg viewBox="0 0 ${{W}} ${{H}}" role="img" aria-label="Saldo de teste, de US$ ${{f(P[0][1])}} a US$ ${{f(P[P.length-1][1])}}">`+
   marcas.map(v=>`<line x1="${{e}}" x2="${{W-8}}" y1="${{y(v)}}" y2="${{y(v)}}" stroke="#2b3139"/><text x="${{e-8}}" y="${{y(v)+4}}" text-anchor="end" fill="#848e9c" font-size="12">${{f(v)}}</text>`).join('')+
   `<line x1="${{e}}" x2="${{W-8}}" y1="${{y(D.base)}}" y2="${{y(D.base)}}" stroke="#848e9c" stroke-dasharray="4 4"/>`+
   `<path d="M${{P.map(p=>x(p[0]).toFixed(1)+' '+y(p[1]).toFixed(1)).join('L')}}" fill="none" stroke="#eaecef" stroke-width="2" stroke-linejoin="round"/>`+
   `<text x="${{e}}" y="${{H-4}}" fill="#848e9c" font-size="12">${{q(t0)}}</text><text x="${{W-8}}" y="${{H-4}}" text-anchor="end" fill="#848e9c" font-size="12">${{q(t1)}}</text>`+
   `<g id="mira" visibility="hidden"><line y1="8" y2="${{H-b}}" stroke="#848e9c"/><circle r="4" fill="#eaecef" stroke="#161a1e" stroke-width="2"/></g></svg><div id="dica" hidden></div>`;
  const mira=g.querySelector('#mira'),dica=g.querySelector('#dica');
  g.onpointermove=ev=>{{const t=t0+(ev.clientX-g.getBoundingClientRect().left-e)/(W-e-8)*(t1-t0);let i=P.findIndex(p=>p[0]>=t);if(i<0)i=P.length-1;
   const p=P[i],X=x(p[0]);mira.setAttribute('visibility','visible');mira.children[0].setAttribute('x1',X);mira.children[0].setAttribute('x2',X);mira.children[1].setAttribute('cx',X);mira.children[1].setAttribute('cy',y(p[1]));
   dica.hidden=false;dica.textContent=`${{q(p[0])}}: US$ ${{f(p[1])}}`;dica.style.left=Math.min(X+8,W-dica.offsetWidth-8)+'px'}};
  g.onpointerleave=()=>{{mira.setAttribute('visibility','hidden');dica.hidden=true}};
 }};
 desenhar();addEventListener('resize',desenhar);
}}
</script></body></html>
"""
    destino.parent.mkdir(parents=True, exist_ok=True)
    provisorio = destino.with_suffix(".tmp")
    provisorio.write_text(html, encoding="utf-8")
    provisorio.replace(destino)
