// Gráfico de velas em SVG: zoom com a roda, arraste com o mouse ou o toque e setas do teclado.
const NS = 'http://www.w3.org/2000/svg';
const COR = { up: '#0ecb81', down: '#f6465d', warn: '#f0b90b', muted: '#848e9c', line: '#2b3139', text: '#eaecef', bg: '#0b0e11' };
const EIXO = 84, RODAPE = 24, TOPO = 12, MIN = 20;

export const casas = (p) => (p >= 10000 ? 1 : p >= 100 ? 2 : 3);
export const preco = (p) => p.toLocaleString('pt-BR', { minimumFractionDigits: casas(p), maximumFractionDigits: casas(p) });

function el(nome, atributos, texto) {
  const e = document.createElementNS(NS, nome);
  for (const [k, v] of Object.entries(atributos)) { if (k === 'style') e.style.cssText = v; else e.setAttribute(k, v); }
  if (texto !== undefined) e.textContent = texto;
  return e;
}

export class Grafico {
  constructor(alvo, aoLer) {
    this.alvo = alvo; this.aoLer = aoLer;
    this.velas = []; this.linhas = []; this.marcas = []; this.tecnicas = { horizontais: [], linhas: [] }; this.n = 110; this.fim = 0; this.mouse = null;
    new ResizeObserver(() => this.pedir()).observe(alvo);
    alvo.addEventListener('wheel', (e) => { e.preventDefault(); this.zoom(e.deltaY > 0 ? 1.12 : 0.89); }, { passive: false });
    alvo.addEventListener('pointerdown', (e) => { this.arraste = { x: e.clientX, fim: this.fim }; alvo.setPointerCapture(e.pointerId); });
    alvo.addEventListener('pointermove', (e) => {
      const r = alvo.getBoundingClientRect();
      if (this.arraste) this.mover(this.arraste.fim + (e.clientX - this.arraste.x) / ((r.width - EIXO) / this.n));
      this.mouse = { x: e.clientX - r.left, y: e.clientY - r.top }; this.pedir();
    });
    const soltar = () => { this.arraste = null; };
    alvo.addEventListener('pointerup', soltar); alvo.addEventListener('pointercancel', soltar);
    alvo.addEventListener('pointerleave', () => { this.mouse = null; this.pedir(); });
    alvo.addEventListener('keydown', (e) => {
      const acao = { ArrowLeft: () => this.mover(this.fim + 10), ArrowRight: () => this.mover(this.fim - 10), '+': () => this.zoom(0.8), '=': () => this.zoom(0.8), '-': () => this.zoom(1.25), End: () => this.mover(0) }[e.key];
      if (acao) { e.preventDefault(); acao(); }
    });
  }
  // `fim` é quantas velas ficaram à direita, fora da tela.
  mover(fim) { this.fim = Math.max(0, Math.min(fim, this.velas.length - MIN)); this.pedir(); }
  zoom(f) { this.n = Math.max(MIN, Math.min(this.n * f, Math.max(MIN, this.velas.length))); this.mover(this.fim); }
  mostrar({ velas, linhas, marcas, tecnicas, tempoMs }) { Object.assign(this, { velas, linhas, marcas, tecnicas, tempoMs }); this.mover(this.fim); }
  pedir() { if (!this.quadro) this.quadro = requestAnimationFrame(() => { this.quadro = 0; this.desenhar(); }); }

  desenhar() {
    const { width: L, height: A } = this.alvo.getBoundingClientRect();
    if (!L || !A) return;
    const svg = el('svg', { viewBox: `0 0 ${L} ${A}`, 'aria-hidden': 'true' });
    this.alvo.replaceChildren(svg);
    if (!this.velas.length) { svg.append(el('text', { x: 16, y: 28 }, 'Carregando as velas.')); this.aoLer(null); return; }
    const ate = this.velas.length - Math.round(this.fim), de = Math.max(0, ate - Math.round(this.n)), v = this.velas.slice(de, ate);
    const passoMinimo = 24, W = L - EIXO, H = A - RODAPE - TOPO, margem = this.linhas.length ? Math.min(150, W * 0.28) : passoMinimo, passo = (W - margem) / Math.max(v.length, MIN);
    const x = (i) => (i + 0.5) * passo;
    let min = Math.min(...v.map((c) => c[3])), max = Math.max(...v.map((c) => c[2]));
    const faixa = max - min || max * 0.001;
    for (const l of this.linhas) if (l.preco > min - faixa && l.preco < max + faixa) { min = Math.min(min, l.preco); max = Math.max(max, l.preco); }
    const folga = (max - min || max * 0.001) * 0.06; min -= folga; max += folga;
    const y = (p) => TOPO + ((max - p) / (max - min)) * H;

    const bruto = (max - min) / 6, base = 10 ** Math.floor(Math.log10(bruto)), degrau = [1, 2, 5, 10].map((k) => k * base).find((k) => k >= bruto);
    const grades = [];
    for (let p = Math.ceil(min / degrau) * degrau; p < max; p += degrau) {
      svg.append(el('line', { x1: 0, x2: W, y1: y(p), y2: y(p), stroke: COR.line, 'stroke-opacity': 0.5 }));
      grades.push(p);
    }
    const cadaRotulo = Math.max(1, Math.ceil(96 / passo));
    v.forEach((c, i) => {
      if (i % cadaRotulo || x(i) < 30 || x(i) > W - 40) return;
      const f = this.tempoMs >= 3600000 ? { day: '2-digit', month: '2-digit', hour: '2-digit' } : { day: '2-digit', hour: '2-digit', minute: '2-digit' };
      svg.append(el('text', { x: x(i), y: A - 7, 'text-anchor': 'middle' }, new Date(c[0]).toLocaleString('pt-BR', { ...f, timeZone: 'America/Sao_Paulo' })));
    });

    const maxVol = Math.max(...v.map((c) => c[5])) || 1, corpo = Math.max(1, Math.min(passo * 0.7, 14));
    const caminhos = { up: ['', '', ''], down: ['', '', ''] };
    v.forEach((c, i) => {
      const k = caminhos[c[4] >= c[1] ? 'up' : 'down'], cx = x(i), alto = y(Math.max(c[1], c[4])), h = Math.max(1, Math.abs(y(c[1]) - y(c[4]))), hv = (c[5] / maxVol) * H * 0.14;
      k[0] += `M${cx} ${y(c[2])}V${y(c[3])}`;
      k[1] += `M${cx - corpo / 2} ${alto}h${corpo}v${h}h${-corpo}z`;
      k[2] += `M${cx - corpo / 2} ${A - RODAPE - hv}h${corpo}v${hv}h${-corpo}z`;
    });
    for (const [lado, [pavio, caixa, volume]] of Object.entries(caminhos)) {
      svg.append(el('path', { d: volume, fill: COR[lado], 'fill-opacity': 0.18 }), el('path', { d: pavio, stroke: COR[lado] }), el('path', { d: caixa, fill: COR[lado] }));
    }

    const onde = (ms) => (ms - v[0][0]) / this.tempoMs - 0.5;
    // Técnicas: por baixo das linhas da operação, com o nome à esquerda. Nada muda a escala do gráfico.
    const recorte = el('clipPath', { id: 'area' }); recorte.append(el('rect', { x: 0, y: TOPO, width: W, height: H })); svg.append(recorte);
    const camada = el('g', { 'clip-path': 'url(#area)' }), grupos = []; svg.append(camada);
    for (const l of this.tecnicas.linhas) {
      const cor = l.tipo === 'LTA' ? COR.up : COR.down, x1 = x(onde(l.inicio)) , x2 = x(onde(l.fim));
      const passoY = x2 > x1 ? (y(l.preco_fim) - y(l.preco_inicio)) / (x2 - x1) : 0, fim = Math.max(x2, x(v.length - 1) + 40);
      camada.append(el('line', { x1, y1: y(l.preco_inicio), x2: fim, y2: y(l.preco_fim) + passoY * (fim - x2), stroke: cor, 'stroke-width': 1.5, 'stroke-dasharray': l.ia ? 'none' : '2 3' }));
      const tx = Math.max(x1, W * 0.45); camada.append(el('text', { x: tx, y: y(l.preco_inicio) + passoY * (tx - x1) - 6, class: 'nome', style: `fill:${cor}` }, `${l.tipo}, ${l.toques} toques`));
    }
    for (const h of [...this.tecnicas.horizontais].sort((a, b) => b.preco - a.preco)) {
      if (h.preco < min || h.preco > max) continue;
      const yy = y(h.preco), g = grupos.at(-1);
      camada.append(el('line', { x1: 0, x2: W, y1: yy, y2: yy, stroke: COR.muted, 'stroke-opacity': 0.75, 'stroke-dasharray': h.ia ? 'none' : '2 3' }));
      if (g && yy - g.y < 14) g.nomes.push(h.nome); else grupos.push({ y: yy, nomes: [h.nome] });
    }
    // Linhas coladas dividem um nome só, no lugar da primeira. O nome completo fica na dica do mouse.
    for (const g of grupos) {
      const nome = el('text', { x: 6, y: g.y - 4, class: 'nome forte' }, g.nomes.slice(0, 2).join(' + ') + (g.nomes.length > 2 ? ` + ${g.nomes.length - 2}` : ''));
      nome.append(el('title', {}, g.nomes.join('; '))); camada.append(nome);
    }
    const ocupados = [];
    const rotulo = (p, texto, cor, tinta) => { // na direita, sem um cobrir o outro
      let t = Math.max(TOPO + 8, Math.min(y(p), A - RODAPE - 8));
      while (ocupados.some((o) => Math.abs(o - t) < 17)) t += 17;
      ocupados.push(t);
      svg.append(el('rect', { x: W, y: t - 8, width: EIXO, height: 16, fill: cor }), el('text', { x: W + 6, y: t + 4, style: `fill:${tinta}` }, texto));
    };
    const ultimo = this.velas.at(-1)[4];
    if (ultimo >= min && ultimo <= max) { svg.append(el('line', { x1: 0, x2: W, y1: y(ultimo), y2: y(ultimo), stroke: COR.muted, 'stroke-dasharray': '1 3' })); rotulo(ultimo, preco(ultimo), COR.text, COR.bg); }
    for (const l of this.linhas) {
      const ini = Math.max(0, l.de ? x(onde(l.de)) : 0), final = l.ate ? Math.min(W, x(onde(l.ate))) : W;
      if (l.preco < min || l.preco > max || ini > W || final < 0) continue;
      svg.append(el('line', { x1: ini, x2: final, y1: y(l.preco), y2: y(l.preco), stroke: COR[l.cor], 'stroke-width': 1.5, 'stroke-dasharray': l.tracejada ? '6 4' : 'none' }));
      svg.append(el('text', { x: W - 6, y: y(l.preco) - 5, 'text-anchor': 'end', class: 'nome', style: `fill:${COR[l.cor]}` }, l.nome));
      rotulo(l.preco, preco(l.preco), COR[l.cor], COR.bg);
    }
    for (const p of grades) if (!ocupados.some((o) => Math.abs(o - y(p)) < 15)) svg.append(el('text', { x: W + 6, y: y(p) + 4 }, preco(p)));
    for (const m of this.marcas) {
      const i = onde(m.quando), cx = x(i);
      if (i < -0.6 || cx > W) continue;
      const c = v[Math.max(0, Math.min(v.length - 1, Math.floor(i + 0.5)))];
      const g = el('g', {}); g.append(el('title', {}, m.nome));
      if (m.escolhida) g.append(el('line', { x1: cx, x2: cx, y1: TOPO, y2: A - RODAPE, stroke: COR.muted, 'stroke-dasharray': '2 4' }));
      if (m.saida) g.append(el('path', { d: `M${cx - 5} ${y(m.saida) - 5}l10 10m0 -10l-10 10`, stroke: COR.text, 'stroke-width': 2 }));
      else if (m.lado > 0) { const b = Math.min(y(c[3]) + 10, A - RODAPE - 12); g.append(el('path', { d: `M${cx} ${b}l6 10h-12z`, fill: COR.up })); }
      else if (m.lado < 0) { const b = Math.max(y(c[2]) - 10, TOPO + 12); g.append(el('path', { d: `M${cx} ${b}l6 -10h-12z`, fill: COR.down })); }
      else g.append(el('circle', { cx, cy: Math.max(y(c[2]) - 12, TOPO + 6), r: 4, fill: COR.bg, stroke: COR.muted, 'stroke-width': 1.5 }));
      svg.append(g);
    }

    let lida = v.at(-1);
    if (this.mouse && this.mouse.x < W) {
      const i = Math.max(0, Math.min(v.length - 1, Math.floor(this.mouse.x / passo)));
      lida = v[i];
      svg.append(el('line', { x1: x(i), x2: x(i), y1: TOPO, y2: A - RODAPE, stroke: COR.muted, 'stroke-opacity': 0.5 }));
      if (this.mouse.y > TOPO && this.mouse.y < A - RODAPE) {
        svg.append(el('line', { x1: 0, x2: W, y1: this.mouse.y, y2: this.mouse.y, stroke: COR.muted, 'stroke-opacity': 0.5 }));
        svg.append(el('rect', { x: W, y: this.mouse.y - 8, width: EIXO, height: 16, fill: COR.line }), el('text', { x: W + 6, y: this.mouse.y + 4, class: 'forte' }, preco(max - ((this.mouse.y - TOPO) / H) * (max - min))));
      }
    }
    this.aoLer(lida);
  }
}
