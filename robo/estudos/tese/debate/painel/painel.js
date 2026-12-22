import { Grafico, preco } from '/grafico.js';

const ATIVOS = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT'];
const MS = { '5min': 300000, '15min': 900000, '1h': 3600000, '4h': 14400000 };
const LADO = { Long: 1, Short: -1, Aguardar: 0 };
const ETAPAS = { bull: 'Bull analisando a melhor compra', bear: 'Bear analisando a melhor venda', juiz: 'Juiz avaliando os dois lados', 'único': 'Comparação: chamada única analisando', 'correção': 'Corrigindo a resposta', pausa: 'Em pausa: espera o horário do gravador oficial', pronto: 'Última análise concluída', falha: 'A última análise falhou' };
const TRILHA = { ensaio: 'ensaio 1', ensaio2: 'ensaio 2', ensaio3: 'ensaio 3', rodada: 'rodada' };
const $ = (id) => document.getElementById(id);
const e = { origem: 'vivo', ativo: 'BTCUSDT', tempo: '15min', caso: null, casos: [], detalhe: null, velas: [], ultimos: {}, conexao: 'conectando', atraso: null, etapa: null, resumo: null, marcada: null, tecnicas: null, passos: [], camadas: new Set(['niveis', 'tendencia', 'zonas', 'referencias']) };

// Todo texto entra por textContent: o que vem da LLM é dado, nunca marcação.
function no(nome, props = {}, ...filhos) {
  const n = document.createElement(nome);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null) continue;
    if (k === 'classe') n.className = v; else if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v);
  }
  n.append(...filhos.flat(Infinity).filter((f) => f !== null && f !== undefined).map((f) => (f instanceof Node ? f : String(f))));
  return n;
}
const num = (x, d = 2) => x.toLocaleString('pt-BR', { minimumFractionDigits: d, maximumFractionDigits: d });
const sinal = (x, d = 2) => (x > 0 ? '+' : '') + num(x, d);
const hora = (t, dia = true) => new Date(t).toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit', ...(dia && { day: '2-digit', month: '2-digit' }) });
const dataCheia = (t) => new Date(t).toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const tom = (x) => (x > 0 ? 'alta' : x < 0 ? 'baixa' : 'apoio');
const tomLado = (d) => ({ Long: 'alta', Short: 'baixa', alta: 'alta', baixa: 'baixa' })[d] || 'apoio';
const historico = () => e.origem !== 'vivo';
async function ler(url) { const r = await fetch(url); const j = await r.json(); if (!r.ok) throw new Error(j.erro || r.status); return j; }

const grafico = new Grafico($('grafico'), (v) => {
  $('leitura').textContent = v ? `${hora(v[0])}  abertura ${preco(v[1])}  máxima ${preco(v[2])}  mínima ${preco(v[3])}  fechamento ${preco(v[4])}` : '';
});

function desenharGrafico() {
  const caso = e.casos.find((c) => c.id === e.caso), linhas = [];
  if (caso?.plano && caso.ativo === e.ativo) {
    const o = caso.operacao, de = Date.parse(caso.momento), ate = o?.saida_em ? Date.parse(o.saida_em) : null, p = caso.plano;
    linhas.push({ preco: o?.entrada || p.entrada, nome: `Entrada ${caso.decisao} (${p.tipo})`, cor: 'text', tracejada: p.tipo !== 'mercado', de, ate }, { preco: p.stop, nome: 'Stop', cor: 'down', de, ate }, { preco: p.alvo, nome: 'Alvo', cor: 'up', de, ate });
  }
  const marcas = e.casos.filter((c) => c.ativo === e.ativo && c.decisao && (!historico() || c.id === e.caso))
    .map((c) => ({ quando: Date.parse(c.momento), lado: LADO[c.decisao], nome: `${c.decisao}, ${hora(c.momento)}`, escolhida: c.id === e.caso }));
  if (caso?.ativo === e.ativo && caso.operacao?.saida_em) marcas.push({ quando: Date.parse(caso.operacao.saida_em), saida: caso.operacao.saida, nome: `Saída simulada por ${caso.operacao.saida_por}, ${hora(caso.operacao.saida_em)}` });
  const tec = e.tecnicas, tecnicas = { horizontais: (tec?.horizontais || []).filter((h) => e.camadas.has(h.grupo)), linhas: e.camadas.has('tendencia') ? tec?.linhas || [] : [] };
  grafico.mostrar({ velas: e.velas, linhas, marcas, tecnicas, tempoMs: MS[e.tempo] });
  $('grafico').setAttribute('aria-label', `Velas de ${e.ativo}${caso?.decisao ? `. Decisão: ${caso.decisao}` : ''}`);
}

function desenharFaixa() {
  const f = $('faixa'), caso = e.casos.find((c) => c.id === e.caso);
  f.classList.toggle('historico', historico());
  if (historico()) {
    f.replaceChildren(no('b', {}, 'Histórico. '), caso ? `Decisão simulada sobre ${dataCheia(caso.momento)} (Brasília). O gráfico para nesse instante, e o resultado não é mostrado.` : 'Escolha uma decisão na lista. Preços de períodos passados.');
  } else {
    const ok = e.conexao === 'tempo real';
    f.replaceChildren(no('b', { classe: ok ? '' : 'aviso' }, ok ? 'Tempo real. ' : `Preços: ${e.conexao}. `), `Binance Futures, perpétuo${ok && e.atraso !== null ? `, atraso de ${num(e.atraso / 1000, 1)} s` : ''}. `, textoEtapa());
  }
}
function textoEtapa() {
  if (!e.etapa) return 'Nenhuma análise feita ainda.';
  const [origem, ativo] = e.etapa.caso.split('|');
  return `${ETAPAS[e.etapa.etapa] || e.etapa.etapa}: ${ativo}${origem !== 'vivo' ? `, histórico (${TRILHA[origem]})` : ''}, às ${hora(e.etapa.quando, false)}.`;
}

function desenharAtivos() {
  $('ativos').replaceChildren(...ATIVOS.map((a) => {
    const c = e.casos.find((x) => x.ativo === a && x.decisao), p = e.ultimos[a];
    return no('button', { 'aria-pressed': a === e.ativo, 'data-ativo': a, onclick: () => trocarAtivo(a) }, no('span', {}, a.replace('USDT', '')), historico() ? '' : no('b', {}, p ? preco(p) : ''),
      no('small', { classe: c ? tomLado(c.decisao) : 'apoio' }, c ? `${c.decisao}, ${hora(c.momento)}` : 'Sem decisão ainda'));
  }));
  $('grafico-titulo').textContent = `${e.ativo} perpétuo`;
}

function desenharLista() {
  $('proxima').textContent = historico() ? `${e.casos.filter((c) => c.decisao).length} de ${e.casos.length} prontas` : e.decidindo ? 'Uma análise por hora, no minuto 30' : 'Análise ao vivo desligada';
  if (!e.casos.length) return $('lista').replaceChildren(no('p', { classe: 'vazio' }, { vivo: e.decidindo ? 'A primeira análise ao vivo aparece aqui no minuto 30, depois que o ensaio terminar.' : 'A análise ao vivo está desligada. Os preços continuam em tempo real.', ensaio: 'O ensaio ainda não começou.', ensaio2: 'O segundo ensaio ainda não começou.', ensaio3: 'O terceiro ensaio ainda não começou.', rodada: 'A rodada completa ainda não começou. Ela depende do seu aceite depois do ensaio.' }[e.origem]));
  $('lista').replaceChildren(...e.casos.map((c) => no('button', { 'aria-pressed': c.id === e.caso, onclick: () => escolher(c.id) },
    no('b', {}, c.ativo.replace('USDT', '')), no('b', { classe: tomLado(c.decisao) }, c.decisao || 'Em análise'),
    no('span', {}, historico() ? dataCheia(c.momento) : hora(c.momento)), no('span', {}, !c.decisao ? '' : c.decisao === 'Aguardar' ? c.motivo_espera : `${c.horizonte} h, plano ${c.plano.id}`))));
}

const ids = (lista) => (lista || []).map((i) => no('button', { classe: 'id', 'aria-pressed': e.marcada === i, 'aria-label': `Mostrar a evidência ${i}`, onclick: () => { e.marcada = e.marcada === i ? null : i; desenharMesa(); $(`ev-${i}`)?.scrollIntoView({ block: 'nearest' }); } }, i));
const descrever = (p) => `${p.id}, ${p.tipo}: entrada ${preco(p.entrada)}, stop ${preco(p.stop)}, alvo ${preco(p.alvo)}, ganho sobre risco ${num(p.rr)} com custo`;

function defensor(nome, lado, f, planos) {
  const p = planos.find((x) => x.id === f?.plano);
  return no('article', {}, no('header', {}, no('h3', { classe: lado }, nome)),
    !f ? no('p', { classe: 'apoio' }, 'Ainda sem resposta.') : [
      f.argumentos.length ? no('ul', {}, f.argumentos.map((a) => no('li', {}, no('span', { classe: 'apoio' }, a.bloco === 'contexto' ? 'Contexto ' : 'Agora '), ids(a.evidencias), no('div', {}, a.texto)))) : no('p', { classe: 'apoio' }, 'Não encontrou bons argumentos.'),
      (f.invertidos || []).map((a) => no('p', {}, no('b', { classe: 'aviso' }, 'Retirado, sinal do outro lado. '), ids(a.evidencias), ` ${a.texto}`)),
      no('dl', { classe: 'campos' }, no('dt', {}, 'Plano proposto'), no('dd', {}, p ? `${descrever(p)}. Saída em até ${f.horizonte} h.` : 'Nenhum'), f.contra?.length ? [no('dt', {}, 'Pesa contra'), no('dd', {}, ids(f.contra))] : null, no('dt', {}, 'Por quê'), no('dd', {}, f.porque))]);
}
const trocou = (d, x) => [d.direcoes[x.evidencia], x.sentido].sort().join() === 'alta,baixa';
const lidasPelo = (f) => f?.resposta?.interpretacao || f?.leituras || [];
const FORCAS = { 3: 'forte', 2: 'média', 1: 'fraca' };
function ladoDaTese(d, titulo, lista, vazio) {
  const xs = d.final.leituras.filter((x) => x.lista === lista), faltou = lista === 'contrarias' ? d.final.omitidas : [];
  return [no('h4', {}, titulo), xs.length ? no('ul', {}, xs.map((x) => no('li', {}, ids([x.evidencia]), no('span', { classe: tomLado(x.certo) }, ` ${x.certo}`), no('span', { classe: 'apoio' }, `, ${x.tempo || '15 min'}, ${FORCAS[x.forca]}, em ${preco(x.preco)}`),
    no('div', {}, x.leitura), x.responde_com.length ? no('div', { classe: 'apoio' }, 'Responde com ', ids(x.responde_com)) : '', x.efeito ? no('div', { classe: 'apoio' }, `Efeito: ${x.efeito}`) : ''))) : no('p', { classe: 'apoio' }, vazio),
  faltou.length ? no('p', { classe: 'aviso' }, 'A IA não respondeu a ', ids(faltou)) : ''];
}
function juiz(d) {
  const f = d.final, r = f?.resposta;
  if (!f) return no('article', {}, no('h3', {}, 'Juiz'), no('p', { classe: 'apoio' }, 'Ainda sem decisão.'));
  const campos = [['Próxima hora', f.direcao_1h === 'sem direção' ? 'Sem direção' : `${f.direcao_1h}, confiança ${f.confianca_declarada ? `${f.confianca} (declarou ${f.confianca_declarada}; as evidências sustentam até ${f.confianca_maxima}, qualidade ${f.qualidade})` : `declarada ${f.confianca}`}`], ['Contexto, 4 h', no('span', {}, `${f.contexto}. ${r?.contexto?.texto || ''} `, ids(r?.contexto?.evidencias))],
    ['Gatilho', no('span', {}, `${r?.gatilho?.texto || 'nenhum'} `, ids(r?.gatilho?.evidencias))], ['Plano', f.plano ? `${descrever(f.plano)}. Saída em até ${f.horizonte} h.` : 'Nenhum']];
  if (f.decisao === 'Aguardar') campos.push(['Motivo da espera', f.motivo_espera]);
  if (r?.depende_de) campos.push(['Depende de', r.depende_de], ['Mudaria se', r.mudaria_se]);
  if (f.invalidacao) campos.push([f.decisao === 'Aguardar' ? 'Reavalia se' : 'Tese errada se', f.invalidacao.map((c) => c.texto).join('; ') || 'Nenhuma condição escolhida'], ['Tese', r?.tese || '']);
  if (f.erros?.length) campos.push(['Recusado', no('span', { classe: 'aviso' }, f.erros.join('; '))]);
  const leitura = f.leituras ? [ladoDaTese(d, 'Sinais a favor', 'favoraveis', 'Nenhum citado.'), ladoDaTese(d, 'Sinais contra e a resposta da IA', 'contrarias', 'Nenhum citado.'), no('h4', {}, 'Decisão')] : r?.interpretacao?.length ? [no('h4', {}, 'Interpretação da IA'), no('ul', {}, r.interpretacao.map((x) => no('li', {}, ids([x.evidencia]), no('span', { classe: tomLado(x.sentido) }, ` ${x.sentido} `),
    trocou(d, x) ? no('b', { classe: 'aviso' }, `trocou o sentido, o técnico é ${d.direcoes[x.evidencia]} `) : '', no('div', {}, x.leitura)))), no('h4', {}, 'Decisão')] : [];
  return no('article', {}, no('h3', {}, 'Juiz'), leitura, no('p', { classe: `veredito ${tomLado(f.decisao)}` }, f.decisao), no('dl', { classe: 'campos' }, campos.flatMap(([k, v]) => [no('dt', {}, k), no('dd', {}, v)])));
}
function significado(d, i) {
  const g = d.glossario?.[d.deteccoes?.find((x) => x.id === i)?.tecnica];
  return g ? no('div', { classe: 'apoio' }, `${g.significado}. Limite: ${g.limite}.`) : '';
}
function desenharMesa() {
  const d = e.detalhe;
  if (!d) { $('mesa-caso').textContent = ''; $('apoio-caso').replaceChildren(); return $('mesa').replaceChildren(no('p', { classe: 'vazio' }, 'Escolha uma decisão para ver o que cada lado defendeu e quais evidências usou.')); }
  $('mesa-caso').textContent = `${d.ativo}, ${historico() ? 'histórico de' : 'ao vivo em'} ${dataCheia(d.momento)}${d.segundos ? `, ${num(d.segundos, 0)} s de análise` : ''}`;
  $('mesa').replaceChildren(defensor('Bull', 'alta', d.bull, d.planos), juiz(d), defensor('Bear', 'baixa', d.bear, d.planos));
  const r = d.final?.resposta, usadas = new Set([...lidasPelo(d.final).map((x) => x.evidencia), ...(r?.contexto?.evidencias || []), ...(r?.gatilho?.evidencias || []), ...[d.bull, d.bear].flatMap((x) => (x?.argumentos || []).flatMap((a) => a.evidencias))]);
  const abertos = [...$('apoio-caso').querySelectorAll('details')].map((x) => x.open);
  const blocos = [['Rascunho do raciocínio do Juiz (texto bruto do modelo)', d.raciocinio], ['Dossiê completo, como a IA recebeu (horários em UTC)', d.dossie]]
    .map(([t, x], i) => no('details', { open: abertos[i] ? '' : null }, no('summary', {}, t), no('pre', { tabindex: 0 }, x || 'Ainda não há texto.')));
  $('apoio-caso').replaceChildren(no('div', { classe: 'evidencias' }, no('h3', {}, 'Detecções e significado'), no('p', { classe: 'apoio' }, d.versao >= 2 ? 'O código detecta e dá o sentido técnico. A IA não muda nenhum dos dois.' : 'Primeiro ensaio: a IA não recebia o significado das técnicas.'),
    no('ul', {}, Object.entries(d.evidencias).map(([i, t]) => no('li', { id: `ev-${i}`, classe: e.marcada === i ? 'citada' : '' }, no('span', {}, i), no('span', { classe: tomLado(d.direcoes[i]) }, d.direcoes[i]), no('span', {}, t, usadas.has(i) ? '' : no('span', { classe: 'apoio' }, ' (não citada)'), significado(d, i)))))), ...blocos);
}

function desenharPosicoes() {
  const caixa = $('tabela'), risco = Number($('risco').value) || 0;
  if (historico()) { $('resumo').replaceChildren(); return caixa.replaceChildren(no('p', { classe: 'vazio' }, e.origem.startsWith('ensaio') ? 'O ensaio só confere leitura, formato e tempo. O resultado de mercado dele não é calculado.' : 'O resultado da rodada fica oculto até a última resposta, para ninguém ajustar o estudo no meio.')); }
  const s = e.resumo, dinheiro = (r) => (risco ? ` (US$ ${sinal(r * risco)})` : '');
  $('resumo').replaceChildren(...[['Resultado encerrado', `${sinal(s.r_encerradas)} R${dinheiro(s.r_encerradas)}`, tom(s.r_encerradas)], ['Resultado em aberto', `${sinal(s.r_abertas)} R${dinheiro(s.r_abertas)}`, tom(s.r_abertas)],
    ['Custos pagos', `${num(s.custo_r)} R`, ''], ['Encerradas', `${s.encerradas}, ${s.ganhos} com ganho`, ''], ['Abertas', s.abertas, '']].map(([k, v, c]) => no('div', {}, no('span', {}, k), no('b', { classe: c }, v))),
    no('p', { classe: 'apoio' }, '1 R é a perda planejada até o stop. Demonstração: poucas operações não provam nada.'));
  const ops = e.casos.filter((c) => c.operacao);
  if (!ops.length) return caixa.replaceChildren(no('p', { classe: 'vazio' }, 'Nenhuma operação simulada ainda. Elas aparecem quando o Juiz decide Long ou Short.'));
  const linha = (c) => {
    const o = c.operacao, p = c.plano, tem = o.entrada;
    const situacao = { encerrada: `Encerrada por ${o.saida_por}`, 'não entrou': `Não entrou: ${o.porque || ''}`, aberta: 'Aberta', 'esperando entrada': `Espera a entrada (${p.tipo})` }[o.estado] || o.estado;
    return no('tr', {}, no('td', {}, no('button', { classe: 'id', onclick: () => escolher(c.id) }, `${c.ativo.replace('USDT', '')} ${hora(c.momento)}`)), no('td', { classe: tomLado(c.decisao) }, c.decisao), no('td', {}, situacao + (o.falha ? ', preço desatualizado' : '')),
      no('td', {}, preco(tem || p.entrada)), no('td', {}, preco(p.stop)), no('td', {}, preco(p.alvo)), no('td', {}, tem ? preco(o.saida || o.preco_atual) : ''), no('td', {}, tem ? `${sinal(o.bruto * 100)}%` : ''), no('td', {}, tem ? `${num((o.custo + o.funding) * 100)}%` : ''),
      no('td', { classe: tom(o.r) }, tem ? `${sinal(o.r)} R${dinheiro(o.r)}` : ''));
  };
  caixa.replaceChildren(no('table', {}, no('thead', {}, no('tr', {}, ['Decisão', 'Lado', 'Situação', 'Entrada', 'Stop', 'Alvo', 'Saída ou atual', 'Bruto', 'Custos', 'Resultado líquido'].map((t) => no('th', { scope: 'col' }, t)))), no('tbody', {}, ops.map(linha))));
}

function desenharTecnicas() {
  const t = e.tecnicas;
  $('tecnicas-quando').textContent = t ? `${e.ativo}, ${t.nome}, ${historico() ? 'no instante da decisão' : `velas fechadas até ${hora(t.ate)}`}` : '';
  if (!t) return $('tecnicas').replaceChildren(no('p', { classe: 'vazio' }, historico() && !e.caso ? 'Escolha uma decisão.' : 'Calculando. A primeira leitura ao vivo leva cerca de 20 segundos.'));
  const d = e.detalhe?.ativo === e.ativo ? e.detalhe : null, lidas = lidasPelo(d?.final);
  const leitura = (x) => {
    const ev = x.chave && d?.deteccoes?.find((y) => y.tempo === t.nome && y.tecnica === x.chave), l = ev && lidas.find((y) => y.evidencia === ev.id);
    return !ev ? '' : [ids([ev.id]), l ? [no('span', { classe: tomLado(l.sentido) }, ` ${l.sentido}. `), l.leitura] : ' não destacou'];
  };
  $('tecnicas').replaceChildren(no('table', {}, no('thead', {}, no('tr', {}, ['Técnica', 'Detectado', 'Sentido técnico', 'Significado', 'A IA recebe?', 'Interpretação do Juiz'].map((x) => no('th', { scope: 'col' }, x)))),
    no('tbody', {}, t.tabela.map((x) => no('tr', {}, no('td', {}, x.tecnica), no('td', {}, x.achado), no('td', { classe: tomLado(x.direcao) }, x.direcao), no('td', {}, `${x.significado}. `, no('span', { classe: 'apoio' }, `Vale: ${x.vale}. Limite: ${x.limite}.`)),
      no('td', { classe: x.ia ? '' : 'apoio' }, x.ia ? 'Sim' : 'Não'), no('td', {}, leitura(x)))))), no('p', { classe: 'vazio' }, 'O código traça, detecta e dá o sentido técnico. A IA lê em texto, interpreta o peso de cada sinal e só depois decide.'));
}
const PASSOS = { bull: 'Bull procura a melhor compra', bear: 'Bear procura a melhor venda', juiz: 'Juiz compara os dois lados', 'único': 'Chamada única, para comparação', 'correção': 'Correção da resposta', pausa: 'Pausa para o gravador oficial', pronto: 'Concluída', falha: 'Falhou' };
function desenharAnalise() {
  const p = e.passos;
  if (!p.length) return $('analise').replaceChildren(no('p', { classe: 'apoio' }, 'Nenhuma análise ainda.'));
  const [origem, ativo, momento] = p[0].caso.split('|'), acabou = ['pronto', 'falha'].includes(p.at(-1).etapa);
  if (acabou || origem !== 'vivo') $('pensando').hidden = true;
  $('analise').replaceChildren(no('p', {}, no('b', { classe: origem === 'vivo' ? '' : 'aviso' }, origem === 'vivo' ? 'Tempo real. ' : 'Histórico. '), `${ativo}${momento ? `, ${dataCheia(momento)}` : ''}`),
    no('ol', {}, p.map((x, i) => { const fim = p[i + 1] ? Date.parse(p[i + 1].quando) : Date.now(), atual = i === p.length - 1 && !acabou;
      return no('li', { classe: atual ? 'atual' : '' }, no('span', {}, PASSOS[x.etapa] || x.etapa, x.texto && x.etapa !== 'pausa' ? `: ${x.texto}` : ''), no('span', {}, x.etapa === 'pronto' ? hora(x.quando, false) : `${num(Math.max(0, fim - Date.parse(x.quando)) / 1000, 0)} s`)); })),
    origem === 'vivo' ? '' : no('p', { classe: 'apoio' }, e.decidindo ? 'A análise ao vivo começa no primeiro minuto 30 depois que o ensaio terminar.' : 'A análise ao vivo está desligada.'));
}
function tudo() { desenharTecnicas(); desenharAnalise(); desenharFaixa(); desenharAtivos(); desenharLista(); desenharMesa(); desenharPosicoes(); desenharGrafico(); }

let pedidoTecnicas = 0;
async function carregarTecnicas() {
  const n = ++pedidoTecnicas;
  e.tecnicas = null; desenharTecnicas();
  if (historico() && !e.caso) return;
  const r = await ler(`/api/tecnicas?ativo=${e.ativo}&tempo=${e.tempo}${historico() ? `&caso=${encodeURIComponent(e.caso)}` : ''}`);
  if (n !== pedidoTecnicas) return;
  e.tecnicas = r; desenharTecnicas(); desenharGrafico();
}
let pedidoVelas = 0;
async function carregarVelas() {
  carregarTecnicas().catch((erro) => { $('tecnicas').replaceChildren(no('p', { classe: 'vazio' }, `Não deu para calcular agora (${erro.message}). Nova tentativa na próxima vela.`)); });
  const n = ++pedidoVelas;
  if (historico() && !e.caso) { e.velas = []; return desenharGrafico(); }
  const r = await ler(`/api/velas?ativo=${e.ativo}&tempo=${e.tempo}${historico() ? `&caso=${encodeURIComponent(e.caso)}` : ''}`);
  if (n !== pedidoVelas) return; // chegou uma escolha mais nova
  e.velas = r.velas; desenharGrafico();
}
let pedidoEstado = 0;
async function atualizar() {
  const n = ++pedidoEstado, r = await ler(`/api/estado?origem=${e.origem}`);
  if (n !== pedidoEstado) return;
  Object.assign(e, { casos: r.casos, resumo: r.resumo, etapa: r.etapa, passos: r.passos, conexao: r.conexao, decidindo: r.decidindo });
  if (!e.casos.some((c) => c.id === e.caso)) e.caso = (e.casos.find((c) => c.ativo === e.ativo && c.decisao) || e.casos.find((c) => c.decisao))?.id || null;
  const caso = e.casos.find((c) => c.id === e.caso);
  if (!caso) e.detalhe = null;
  else if (e.detalhe?.id !== caso.id || !e.detalhe.final) e.detalhe = await ler(`/api/caso?id=${encodeURIComponent(caso.id)}`);
  if (n === pedidoEstado) tudo();
}
async function escolher(id) {
  e.caso = id; e.marcada = null; e.detalhe = await ler(`/api/caso?id=${encodeURIComponent(id)}`);
  e.ativo = e.detalhe.ativo; grafico.fim = 0; tudo(); await carregarVelas();
}
async function trocarAtivo(a) {
  const c = e.casos.find((x) => x.ativo === a && x.decisao);
  if (c) return escolher(c.id);
  e.ativo = a; e.caso = null; e.detalhe = null; grafico.fim = 0; tudo(); await carregarVelas();
}
const apertar = (grupo, b) => grupo.querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', x === b));
$('trilhas').addEventListener('click', async (ev) => {
  const b = ev.target.closest('button'); if (!b) return;
  apertar($('trilhas'), b); Object.assign(e, { origem: b.dataset.origem, caso: null, detalhe: null, casos: [], velas: [], marcada: null }); grafico.fim = 0;
  await atualizar(); const c = e.casos.find((x) => x.id === e.caso); if (c) e.ativo = c.ativo; tudo(); await carregarVelas();
});
$('tempos').addEventListener('click', (ev) => { const b = ev.target.closest('button'); if (b) { apertar($('tempos'), b); e.tempo = b.dataset.tempo; grafico.fim = 0; carregarVelas(); } });
$('camadas').addEventListener('click', (ev) => { const b = ev.target.closest('button'); if (!b) return; const c = b.dataset.camada, liga = !e.camadas.has(c); e.camadas[liga ? 'add' : 'delete'](c); b.setAttribute('aria-pressed', liga); desenharGrafico(); });
$('ultimas').addEventListener('click', () => grafico.mover(0));
$('risco').value = localStorage.getItem('mneme-risco-usd') || '';
$('risco').addEventListener('input', () => { localStorage.setItem('mneme-risco-usd', $('risco').value); desenharPosicoes(); });

const fluxo = new EventSource('/api/fluxo');
fluxo.addEventListener('vela', (ev) => {
  const d = JSON.parse(ev.data);
  const mudou = e.ultimos[d.ativo] !== d.vela[4];
  e.ultimos[d.ativo] = d.vela[4]; e.atraso = d.atraso_ms;
  if (historico()) return;
  if (mudou) { const b = document.querySelector(`[data-ativo="${d.ativo}"] b`); if (b) b.textContent = preco(d.vela[4]); }
  if (d.ativo === e.ativo && d.tempo === e.tempo && e.velas.length) {
    const u = e.velas.at(-1);
    if (u[0] === d.vela[0]) e.velas[e.velas.length - 1] = d.vela; else if (d.vela[0] > u[0]) { e.velas.push(d.vela); setTimeout(() => carregarVelas().catch(falhou), 4000); }
    grafico.pedir();
  }
});
fluxo.addEventListener('conexao', (ev) => { e.conexao = JSON.parse(ev.data).estado; desenharFaixa(); });
fluxo.addEventListener('recarregar', () => { if (!historico()) carregarVelas(); });
fluxo.addEventListener('pensando', (ev) => {
  const d = JSON.parse(ev.data), p = $('pensando'), colado = p.hidden || p.scrollTop + p.clientHeight > p.scrollHeight - 30;
  p.hidden = false; p.textContent = d.texto || d.raciocinio; if (colado) p.scrollTop = p.scrollHeight;
});
fluxo.addEventListener('mudou', () => atualizar().catch(falhou));
fluxo.onopen = () => { atualizar().then(carregarVelas).catch(falhou); };
fluxo.onerror = () => { e.conexao = 'painel sem servidor, tentando de novo'; desenharFaixa(); };
setInterval(() => { if (!historico()) desenharFaixa(); desenharAnalise(); }, 2000);
function falhou(erro) { e.conexao = `falha ao ler (${erro.message})`; desenharFaixa(); }
