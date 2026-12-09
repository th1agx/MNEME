// MNEME Sinais: desenha o card no canto da corretora. Tudo fica dentro de um shadow DOM próprio:
// a extensão não lê, não clica e não altera nada da página da corretora. Quem opera é sempre a pessoa.
(function () {
  if (window.__mnemeSinais) return;
  window.__mnemeSinais = true;
  const L = globalThis.MnemeLogica;
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const CORRETORA = L.corretora(location.hostname);

  const host = document.createElement("div");
  host.style.cssText = "position:fixed;right:16px;bottom:16px;z-index:2147483647;";
  document.documentElement.appendChild(host);
  const raiz = host.attachShadow({ mode: "closed" });
  raiz.innerHTML = `
    <style>
      .card{font:600 14px/1.3 -apple-system,Segoe UI,Roboto,sans-serif;color:#fff;background:#1b1f27;border-radius:14px;
        box-shadow:0 8px 28px rgba(0,0,0,.45);width:250px;overflow:hidden;user-select:none}
      .topo{display:flex;justify-content:space-between;align-items:center;padding:8px 12px;background:#11141a;cursor:move;font-size:12px;color:#9aa4b2}
      .topo button{background:none;border:0;color:#9aa4b2;font-size:14px;cursor:pointer}
      .topo .pares{max-width:86px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:11px;color:#cfd6e0}
      .seletor{padding:8px;border-bottom:1px solid #303744;background:#171b22;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px}
      .seletor[hidden]{display:none}
      .seletor button{border:1px solid #3a4150;border-radius:6px;background:#262d38;color:#e2e8f0;padding:5px;font:600 11px -apple-system,Segoe UI,sans-serif;cursor:pointer}
      .seletor button.ativo{border-color:#2f6fed;background:#1d3f7a}
      .corpo{padding:12px}
      .grande{font-size:30px;font-weight:800;letter-spacing:.5px;text-align:center;padding:10px;border-radius:10px;margin:6px 0}
      .call{background:#13a85b}.put{background:#e0384b}.neutro{background:#3a4150}
      .linha{display:flex;justify-content:space-between;font-size:13px;color:#cfd6e0;margin-top:4px}
      .tempo{font-size:22px;text-align:center;margin-top:6px}
      .acoes{display:flex;gap:6px;margin-top:10px}
      .acoes input{width:70px;padding:6px;border-radius:8px;border:0;background:#2a303b;color:#fff;font:inherit}
      .acoes button{flex:1;padding:7px;border:0;border-radius:8px;font:inherit;cursor:pointer;background:#2f6fed;color:#fff}
      .acoes button.nao{background:#3a4150}
      .msg{font-size:12px;color:#9aa4b2;text-align:center;margin-top:8px}
      .teste{margin-top:12px;padding-top:10px;border-top:1px solid #6a5522}
      .teste .rotulo{font-size:11px;color:#f6c85f;text-align:center;font-weight:800}
      .teste .direcao{font-size:18px;font-weight:800;text-align:center;margin-top:6px}
      .teste .acoes button{background:#7a5c19}
      .forex-sombra{margin-top:12px;padding-top:10px;border-top:1px solid #315b51;max-height:220px;overflow:auto}
      .forex-sombra .rotulo{font-size:11px;color:#70d5ae;text-align:center;font-weight:800;margin-bottom:6px}
      .forex-item{padding:6px 0;border-top:1px solid #303744}
      .forex-item .compra{color:#34d399}.forex-item .venda{color:#fb7185}
      .forex-item .msg{margin-top:3px}
      .historico{max-height:300px;overflow:auto;margin-top:8px;border-top:1px solid #303744;padding-top:6px}
      .historico .msg{text-align:left;padding:3px 0}
      .min .corpo{display:none}
      .min .seletor{display:none}
      @media (max-width:1500px), (max-height:900px){
        .card{width:min(230px,calc(100vw - 16px));max-height:76dvh;display:flex;flex-direction:column;border-radius:11px}
        .topo{flex:none;gap:5px;padding:6px 8px;touch-action:none}
        .topo>span:first-child{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
        .topo>span:last-child{display:flex;align-items:center;gap:2px;flex:none}
        .topo button{padding:2px;font-size:13px;line-height:1}
        .topo .pares{max-width:52px;font-size:10px}
        .seletor{flex:none;padding:6px;gap:4px}
        .seletor button{padding:4px;font-size:10px}
        .corpo{flex:1;min-height:0;overflow:auto;overscroll-behavior:contain;padding:8px}
        .grande{font-size:24px;padding:7px;margin:5px 0}
        .linha{font-size:11px}
        .tempo{font-size:19px;margin-top:4px}
        .msg{font-size:11px;margin-top:5px}
        .teste,.forex-sombra{margin-top:8px;padding-top:7px}
        .forex-sombra{max-height:145px}
        .historico{max-height:180px}
      }
    </style>
    <div class="card"><div class="topo"><span>MNEME · sinais</span><span><button class="pares" title="escolher paridade">Todas ▾</button><button class="hist" title="histórico do cenário">▦</button><button class="som" title="desativar som" aria-pressed="true">🔔</button><button class="graf" title="leitura no gráfico">📈</button><button class="min" title="minimizar">–</button></span></div><div class="seletor" hidden></div><div class="corpo"></div></div>`;
  const card = raiz.querySelector(".card"), corpo = raiz.querySelector(".corpo");
  raiz.querySelector(".topo .min").onclick = () => card.classList.toggle("min");
  raiz.querySelector(".topo .graf").onclick = () => {
    // Com o gráfico da corretora na tela, o MNEME desenha em cima das velas dela; sem ele, abre a camada própria.
    const T = globalThis.MnemeTela, G = globalThis.MnemeGrafico;
    if (T && T.temGrafico()) T.alternar(); else if (G) G.alternar();
  };
  let som = true;
  const botaoSom = raiz.querySelector(".topo .som");
  function mostrarSom() {
    botaoSom.textContent = som ? "🔔" : "🔕";
    botaoSom.title = som ? "desativar som" : "ativar som";
    botaoSom.setAttribute("aria-pressed", String(som));
  }
  chrome.storage.local.get(["som"]).then((configuracao) => {
    som = L.somLigado(configuracao.som);
    mostrarSom();
  });
  let audio = null;
  botaoSom.onclick = () => {
    som = !som;
    chrome.storage.local.set({ som });
    mostrarSom();
    if (som) bip(true);
  };
  const botaoPares = raiz.querySelector(".topo .pares"), seletor = raiz.querySelector(".seletor");
  let ativoSelecionado = "", pares = [];
  function mostrarPares() {
    botaoPares.textContent = ativoSelecionado || "Todas";
    seletor.innerHTML = L.paresDoMenu(pares).map((p) => {
      const nome = p.ativo || "Todas";
      const classe = p.ativo === ativoSelecionado ? "ativo" : "";
      return `<button class="${classe}" data-ativo="${esc(p.ativo)}">${esc(nome)}${p.tempo_grafico ? ` · ${esc(p.tempo_grafico)}` : ""}</button>`;
    }).join("");
    seletor.querySelectorAll("button").forEach((botao) => {
      botao.onclick = () => {
        ativoSelecionado = botao.dataset.ativo || "";
        enviar({ tipo: "selecionar_ativo", ativo: ativoSelecionado }, () => {});
        seletor.hidden = true;
        mostrarPares();
        window.dispatchEvent(new Event("mneme:ativo"));
        buscar();
        if (historicoAberto) buscarHistorico();
      };
    });
  }
  botaoPares.onclick = () => {
    if (!seletor.hidden) { seletor.hidden = true; return; }
    enviar({ tipo: "pares" }, (r) => {
      if (r && !r.erro) { pares = Array.isArray(r.pares) ? r.pares : []; mostrarPares(); seletor.hidden = false; }
    });
  };
  enviar({ tipo: "configuracao" }, (r) => { ativoSelecionado = r && r.ativo ? r.ativo : ""; mostrarPares(); });

  let historicoAberto = false, historico = null, erroHistorico = "";
  raiz.querySelector(".topo .hist").onclick = () => {
    historicoAberto = !historicoAberto;
    if (historicoAberto) buscarHistorico();
    desenhar();
  };

  // Arrastar pelo topo.
  let arrasto = null;
  raiz.querySelector(".topo").addEventListener("mousedown", (e) => { arrasto = { x: e.clientX, y: e.clientY, r: parseInt(host.style.right), b: parseInt(host.style.bottom) }; });
  window.addEventListener("mousemove", (e) => { if (!arrasto) return; host.style.right = `${arrasto.r - (e.clientX - arrasto.x)}px`; host.style.bottom = `${arrasto.b - (e.clientY - arrasto.y)}px`; });
  window.addEventListener("mouseup", () => { arrasto = null; });

  // Depois de recarregar a extensão, a cópia antiga deste script perde a ligação: ela se desliga sozinha, sem erro.
  const timers = [];
  function enviar(msg, cb) {
    try {
      if (!chrome.runtime || !chrome.runtime.id) throw new Error("sem contexto");
      chrome.runtime.sendMessage(msg, cb);
    } catch (e) {
      timers.forEach(clearInterval);
      host.remove();
    }
  }

  function bip(alto) {
    if (!som) return;
    try {
      const Contexto = window.AudioContext || window.webkitAudioContext;
      audio ||= new Contexto();
      if (audio.state === "suspended") audio.resume();
      const o = audio.createOscillator(), g = audio.createGain();
      o.frequency.value = alto ? 880 : 520; o.connect(g); g.connect(audio.destination); g.gain.value = 0.08;
      o.start(); o.stop(audio.currentTime + 0.18);
    } catch (e) { /* sem som, segue */ }
  }

  let sinais = [], testes = [], estudos = [], estudosMonitorados = [], forexSombra = [], ultimo = null, dia = null, bloqueios = [], erro = "", desvio = 0, ultimoAvisado = "", ultimaFase = "", ultimaFaseTeste = "", respondidos = new Set();

  function buscar() {
    enviar({ tipo: "sinais" }, (r) => {
      if (chrome.runtime.lastError || !r) { erro = "extensão sem resposta"; return; }
      if (r.erro) { erro = r.erro; return; }
      erro = ""; sinais = r.sinais || []; testes = r.testes || []; estudos = r.estudos || []; estudosMonitorados = r.estudos_monitorados || []; forexSombra = r.forex_sombra || []; ultimo = r.ultimo || null; dia = r.dia || null; bloqueios = r.bloqueios || [];
      if (r.agora) desvio = Date.parse(r.agora) - Date.now(); // usa o relógio do servidor
    });
  }

  function buscarHistorico() {
    enviar({ tipo: "historico" }, (r) => {
      if (chrome.runtime.lastError || !r) { erroHistorico = "extensão sem resposta"; return; }
      if (r.erro) { erroHistorico = r.erro; return; }
      erroHistorico = "";
      historico = r;
      desenhar();
    });
  }

  function registrar(sinal, entrou, seletor) {
    const campo = raiz.querySelector(seletor || "input");
    const p = entrou ? L.payout(campo ? campo.value : "") : null;
    if (entrou && p === null) { campo && (campo.style.outline = "2px solid #e0384b"); return; }
    enviar({ tipo: "entrada", entrada: { sinal_id: sinal.id, entrou, payout: p, corretora: CORRETORA } }, () => {});
    respondidos.add(sinal.id);
    desenhar();
  }

  function blocoTeste(atual, agora, destaque = false) {
    if (!atual) return "";
    const { sinal, fase } = atual;
    const chave = `teste|${sinal.id}|${fase}`;
    if (chave !== ultimaFaseTeste) {
      ultimaFaseTeste = chave;
      if (fase === "preparar") bip(false);
      if (fase === "entrar") bip(true);
    }
    const chamada = L.chamadaTeste(sinal, fase);
    const lado = sinal.direcao === "CALL" ? "call" : "put";
    const resultado = fase === "resultado" ? `<div class="grande ${sinal.resultado === "ganho" ? "call" : sinal.resultado === "perda" ? "put" : "neutro"}">${esc(String(sinal.resultado).toUpperCase())}</div>` : `<div class="grande ${lado}">${chamada.direcao}</div>`;
    const tempo = fase === "preparar" || fase === "andamento" ? `<div class="tempo">${L.contagem(sinal, fase, agora)}</div>` : "";
    const pedir = (fase === "entrar" || fase === "andamento") && !respondidos.has(sinal.id)
      ? `<div class="acoes acoes-teste"><input placeholder="payout %" inputmode="decimal"><button class="validar">testei no demo</button><button class="ignorar">não entrei</button></div>` : "";
    const classe = destaque ? "teste destaque" : "teste";
    return `<div class="${classe}"><div class="rotulo">${esc(chamada.titulo)}</div><div class="linha"><span>${esc(sinal.ativo)} · ${esc(sinal.tempo_grafico || "?")}</span><span>entrada ${new Date(sinal.entrada_em).toLocaleTimeString().slice(0, 5)}</span></div>${resultado}
      <div class="linha"><span>expiração ${esc(sinal.expiracao_min)} min</span><span>conta demo</span></div>${tempo}${pedir}<div class="msg">${esc(chamada.instrucao)} Hipótese em validação; fora do placar oficial.</div></div>`;
  }

  function blocoEstudo(atual, agora) {
    if (!atual) return "";
    const { sinal, fase } = atual;
    const lado = sinal.direcao === "CALL" ? "call" : "put";
    const etapa = { preparar: "prepare observação", entrar: "janela de estudo", andamento: "acompanhando", apurando: "apurando", resultado: "resultado" }[fase] || "estudo";
    const direcao = sinal.direcao === "CALL" ? "▲ CALL" : "▼ PUT";
    const tempo = fase === "preparar" || fase === "andamento" ? `<div class="tempo">${L.contagem(sinal, fase, agora)}</div>` : "";
    return `<div class="teste"><div class="rotulo">ESTUDO H1/M15 · ${esc(etapa)}</div><div class="linha"><span>${esc(sinal.nome || "Estratégia em estudo")}</span><span>${esc(sinal.ativo)} · ${esc(sinal.tempo_grafico || "15m")}</span></div>
      <div class="grande ${lado}">${direcao}</div><div class="linha"><span>horizonte ${esc(sinal.expiracao_min)} min</span><span>fechamento M15</span></div>${tempo}<div class="msg">${esc(sinal.aviso || "Estudo em validação — não operar.")}</div></div>`;
  }

  function painelEstudo(atual, monitorados, agora) {
    const ativo = blocoEstudo(atual, agora);
    if (ativo || !monitorados.length) return ativo;
    const nomes = monitorados.map((e) => `${esc(e.ativo)} · ${esc(e.tempo_grafico)} · ${esc(e.nome)}`).join("<br>");
    return `<div class="teste"><div class="rotulo">ESTUDOS H1/M15 · MONITORANDO</div><div class="msg">${nomes}<br>Sem confluência ativa agora. Estudo em validação — não operar.</div></div>`;
  }

  function horaBrt(valor) {
    if (!valor) return "—";
    const data = new Date(valor);
    return Number.isNaN(data.getTime()) ? "—" : new Intl.DateTimeFormat("pt-BR", {
      timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit"
    }).format(data);
  }

  function painelForexSombra(itens) {
    if (!itens || !itens.length) return "";
    const linhas = itens.slice(0, 5).map((sinal) => {
      const aberta = sinal.situacao === "aberta";
      const resultado = String(sinal.resultado || "").toLowerCase();
      const estado = aberta ? "ABERTA · SIMULADO"
        : sinal.situacao === "sem_preco" ? "SEM PREÇO · SIMULADO"
          : resultado ? `${resultado.toUpperCase()} · SIMULADO` : "APURADA · SIMULADO";
      const pnl = sinal.pnl_simulado !== null && sinal.pnl_simulado !== undefined && Number.isFinite(Number(sinal.pnl_simulado))
        ? `P&L ${Number(sinal.pnl_simulado).toLocaleString("pt-BR", { signDisplay: "always", minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : "";
      const fechamento = sinal.encerrado_em ? horaBrt(sinal.encerrado_em) : (aberta ? "em andamento" : horaBrt(sinal.expira_em));
      const lado = sinal.direcao === "COMPRA" ? "compra" : "venda";
      return `<div class="forex-item"><div class="linha"><strong>${esc(sinal.ativo)} · ${esc(sinal.tempo_grafico)}</strong><strong class="${lado}">${esc(sinal.direcao)}</strong></div>
        <div class="linha"><span>${horaBrt(sinal.entrada_em)} → ${fechamento}</span><span>${esc(estado)}</span></div>${pnl ? `<div class="msg">${esc(pnl)}</div>` : ""}</div>`;
    }).join("");
    return `<div class="forex-sombra"><div class="rotulo">FOREX · SINAIS DO MOTOR EM SIMULAÇÃO</div>${linhas}</div>`;
  }

  // O HUD atualiza várias vezes por minuto. Guardamos a leitura da pessoa antes de
  // trocar o HTML, pois um elemento novo começa sempre no topo.
  function atualizarCorpo(html) {
    const rolagemDoCorpo = corpo.scrollTop;
    const rolagemDoForex = raiz.querySelector(".forex-sombra")?.scrollTop;
    const rolagemDoHistorico = raiz.querySelector(".historico")?.scrollTop;
    corpo.innerHTML = html;
    L.restaurarRolagem(rolagemDoCorpo, corpo);
    L.restaurarRolagem(rolagemDoForex, raiz.querySelector(".forex-sombra"));
    L.restaurarRolagem(rolagemDoHistorico, raiz.querySelector(".historico"));
  }

  function desenhar() {
    const agora = Date.now() + desvio;
    if (historicoAberto) {
      const linhas = historico ? L.linhasHistorico(historico) : [];
      atualizarCorpo(`<div class="grande neutro">histórico</div><div class="msg">${esc(erroHistorico || "taxa: ganhos ÷ (ganhos + perdas); empates ficam fora")}</div><div class="historico">${linhas.map((linha) => `<div class="msg">${esc(linha)}</div>`).join("")}</div>${painelForexSombra(forexSombra)}`);
      return;
    }
    const atual = L.escolher(sinais, agora);
    const testeAtual = L.escolher(testes, agora);
    const estudoAtual = L.escolher(estudos, agora);
    if (!atual && testeAtual) {
      atualizarCorpo(blocoTeste(testeAtual, agora, true) + painelEstudo(estudoAtual, estudosMonitorados, agora) + painelForexSombra(forexSombra));
      const validar = raiz.querySelector(".validar"), ignorar = raiz.querySelector(".ignorar");
      if (validar) validar.onclick = () => registrar(testeAtual.sinal, true, ".acoes-teste input");
      if (ignorar) ignorar.onclick = () => registrar(testeAtual.sinal, false, ".acoes-teste input");
      return;
    }
    if (!atual) {
      const extra = erro ? [] : L.espera(ultimo, dia, agora, bloqueios);
      atualizarCorpo(`<div class="grande neutro">aguardando</div><div class="msg">${esc(erro || "sem recomendação aprovada agora")}</div>` +
        extra.map((x) => `<div class="msg" style="color:#cfd6e0;margin-top:6px">${esc(x)}</div>`).join("") +
        blocoTeste(testeAtual, agora) + painelEstudo(estudoAtual, estudosMonitorados, agora) + painelForexSombra(forexSombra));
      const validar = raiz.querySelector(".validar"), ignorar = raiz.querySelector(".ignorar");
      if (validar && testeAtual) validar.onclick = () => registrar(testeAtual.sinal, true, ".acoes-teste input");
      if (ignorar && testeAtual) ignorar.onclick = () => registrar(testeAtual.sinal, false, ".acoes-teste input");
      return;
    }
    const { sinal, fase } = atual;
      const observacao = /observa(?:ç|c)/i.test(String(sinal.cenario || ""));
      const chave = `${sinal.id}|${fase}`;
      if (chave !== ultimaFase) {
        ultimaFase = chave;
        if (fase === "preparar" && ultimoAvisado !== sinal.id) { ultimoAvisado = sinal.id; bip(false); }
        if (fase === "entrar") bip(true);
      }
      const experimental = /sugest(?:ão|ao)|experimental/i.test(String(sinal.cenario || ""));
      const lado = sinal.direcao === "CALL" ? "call" : "put";
      const seta = observacao ? (sinal.direcao === "CALL" ? "VIÉS DE ALTA" : "VIÉS DE BAIXA") : (sinal.direcao === "CALL" ? "▲ CALL" : "▼ PUT");
      const titulo = observacao ? "observação" : experimental ? (fase === "entrar" ? "sugestão agora" : "sugestão experimental") : { preparar: "prepare", entrar: "ENTRE AGORA", andamento: "em andamento", apurando: "apurando", resultado: "resultado" }[fase];
      let meio = `<div class="grande ${lado}">${seta}</div>`;
      if (fase === "resultado") {
        const cor = sinal.resultado === "ganho" ? "call" : sinal.resultado === "perda" ? "put" : "neutro";
        meio = `<div class="grande ${cor}">${esc(String(sinal.resultado).toUpperCase())}</div>`;
      }
      const tempo = fase === "preparar" || fase === "andamento" ? `<div class="tempo">${L.contagem(sinal, fase, agora)}</div>` : "";
    const pedir = !observacao && (fase === "entrar" || fase === "andamento") && !respondidos.has(sinal.id)
      ? `<div class="acoes"><input placeholder="payout %" inputmode="decimal"><button class="sim">entrei</button><button class="nao">não</button></div>` : "";
    atualizarCorpo(`<div class="linha"><span>${esc(sinal.ativo)} · ${esc(sinal.tempo_grafico || "?")}</span><span>${titulo}</span></div>${meio}
        <div class="linha"><span>expiração ${esc(sinal.expiracao_min)} min</span><span>entrada ${new Date(sinal.entrada_em).toLocaleTimeString().slice(0, 5)}</span></div>
        ${tempo}${pedir}${observacao ? '<div class="msg">Estudo ativo — não operar.</div>' : experimental ? '<div class="msg">Sugestão para operação manual — valide antes de entrar.</div>' : ""}<div class="msg">${esc(sinal.cenario)}</div>${painelEstudo(estudoAtual, estudosMonitorados, agora)}${painelForexSombra(forexSombra)}`);
    const sim = raiz.querySelector(".sim"), nao = raiz.querySelector(".nao");
    if (sim) sim.onclick = () => registrar(sinal, true);
    if (nao) nao.onclick = () => registrar(sinal, false);
  }

  buscar();
  timers.push(setInterval(buscar, 2000));
  // Não redesenha enquanto a pessoa digita o payout.
  timers.push(setInterval(() => { if (raiz.activeElement && raiz.activeElement.tagName === "INPUT") return; desenhar(); }, 500));
})();
