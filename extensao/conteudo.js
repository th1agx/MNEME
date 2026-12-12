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
      .card{--linha:#2e3d49;--texto:#eaecef;--apoio:#a5b2bd;font:600 12px/1.35 "IBM Plex Sans",Segoe UI,sans-serif;color:var(--texto);
        font-variant-numeric:tabular-nums;background:#10151c;border:1px solid var(--linha);border-radius:12px;
        box-shadow:0 8px 30px #05080caa;width:min(302px,calc(100vw - 32px));max-height:54dvh;box-sizing:border-box;
        overflow:hidden;user-select:none;display:flex;flex-direction:column;color-scheme:dark}
      .topo{flex:none;display:flex;justify-content:space-between;align-items:center;gap:6px;padding:6px 8px;background:#141b23;cursor:move}
      .marca{display:flex;align-items:center;gap:6px;white-space:nowrap;letter-spacing:.07em;font-weight:750}
      .marca::before{content:"";width:8px;height:8px;box-sizing:border-box;transform:rotate(45deg);border:1px solid #96d5ee;box-shadow:0 0 7px #84ccee55}
      .controles{display:flex;align-items:center;min-width:0;gap:2px}
      .topo button,.modo button{border:1px solid transparent;border-radius:5px;background:transparent;color:var(--apoio);cursor:pointer;min-height:26px;padding:2px 5px}
      .topo button:hover,.modo button:hover{background:#26323d;color:var(--texto)}
      .topo .pares{max-width:76px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font:inherit;color:var(--texto)}
      .topo .pares[hidden]{display:none}
      .modo{flex:none;display:flex;gap:3px;padding:4px 6px;border-block:1px solid var(--linha);background:#101820}
      .modo button{flex:1;font:inherit;font-size:11px;white-space:nowrap}
      .modo button[aria-pressed="true"]{background:#243746;border-color:#47647b;color:#e0f3ff}
      button:focus-visible,select:focus-visible,input:focus-visible{outline:2px solid #9ddaff;outline-offset:1px}
      .seletor{padding:8px;border-bottom:1px solid #303744;background:#171b22;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px}
      .seletor[hidden]{display:none}
      .seletor{max-height:106px;overflow:auto;flex-shrink:0;overscroll-behavior:contain}
      .seletor button{border:1px solid #3a4150;border-radius:6px;background:#262d38;color:#e2e8f0;padding:5px;font:600 11px -apple-system,Segoe UI,sans-serif;cursor:pointer}
      .seletor button.ativo{border-color:#2f6fed;background:#1d3f7a}
      .corpo,.painel-scan{padding:8px 10px;min-height:0;overflow:auto;overscroll-behavior:contain;scrollbar-width:thin;max-height:228px}
      .corpo[hidden],.painel-scan[hidden],.min .modo,.min .corpo,.min .painel-scan,.min .seletor{display:none}
      .grande{font-size:17px;font-weight:750;text-align:center;padding:5px;border-radius:5px;margin:3px 0;border:1px solid var(--linha)}
      .call{background:#13342c;color:#9ef5ce}.put{background:#3d202b;color:#ffd0d8}.neutro{background:#1c2832}
      .linha{display:flex;justify-content:space-between;gap:5px;font-size:11px;color:#cfd6e0;margin-top:4px}
      .tempo{font-size:16px;text-align:center;margin-top:4px}
      .acoes{display:flex;gap:6px;margin-top:10px}
      .acoes input{width:70px;padding:6px;border-radius:8px;border:0;background:#2a303b;color:#fff;font:inherit}
      .acoes button{flex:1;padding:7px;border:0;border-radius:8px;font:inherit;cursor:pointer;background:#2f6fed;color:#fff}
      .acoes button.nao{background:#3a4150}
      .msg{font-size:11px;color:var(--apoio);text-align:center;margin-top:5px}
      .teste{margin-top:8px;padding-top:7px;border-top:1px solid #6a5522}
      .teste .rotulo{font-size:11px;color:#f6c85f;text-align:center;font-weight:800}
      .teste .direcao{font-size:18px;font-weight:800;text-align:center;margin-top:6px}
      .teste .acoes button{background:#7a5c19}
      .forex-sombra{margin-top:8px;padding-top:7px;border-top:1px solid var(--linha);max-height:135px;overflow:auto}
      .forex-sombra .rotulo{font-size:11px;color:#70d5ae;text-align:center;font-weight:800;margin-bottom:6px}
      .forex-item{padding:6px 0;border-top:1px solid #303744}
      .forex-item .compra{color:#34d399}.forex-item .venda{color:#fb7185}
      .forex-item .msg{margin-top:3px}
      .historico{max-height:145px;overflow:auto;margin-top:6px;border-top:1px solid var(--linha);padding-top:5px}
      .historico .msg{text-align:left;padding:3px 0}
      .scan-campos{display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap}
      .scan-campos label{display:flex;align-items:center;gap:5px;color:var(--apoio)}
      .scan-campos select,.scan-rodar{padding:4px 6px;min-height:27px;border:1px solid #47647b;border-radius:5px;background:#172632;color:var(--texto);font:inherit}
      .scan-rodar{cursor:pointer;color:#e4f6ff;background:#234258}
      .scan-rodar:disabled{color:var(--apoio);border-color:var(--linha);background:#19222b;cursor:default}
      .scan-resultado{--lado:var(--apoio);margin-top:7px;padding:7px 8px;border:1px solid var(--linha);border-left:2px solid var(--lado);border-radius:6px;
        background:repeating-linear-gradient(90deg,transparent 0 15px,#96cfff08 15px 16px),#121d26}
      .scan-resultado[data-lado="1"]{--lado:#8ef1c6}
      .scan-resultado[data-lado="-1"]{--lado:#ffabb9}
      .scan-leitura{display:flex;justify-content:space-between;align-items:center;gap:6px}
      .scan-leitura strong{font-size:17px;line-height:1.2;color:var(--lado)}
      .scan-duracao{padding:2px 6px;border:1px solid currentColor;border-radius:4px;font-size:15px;color:var(--lado);white-space:nowrap}
      .scan-detalhe{color:var(--apoio);font-size:11px;margin-top:3px}
      .scan-progresso{display:block;width:100%;height:5px;accent-color:var(--lado);margin-top:5px}
      .scan-duracao[hidden],.scan-progresso[hidden],.scan-detalhe:empty{display:none}
      .otc-lab{margin-top:8px;border-top:1px solid var(--linha);padding-top:6px}
      .otc-lab summary{cursor:pointer;color:#d5f2ff}
      .otc-lab[hidden],.otc-lab[data-modo="observacao"] :is(.otc-campos,.otc-marcar,.otc-status,.otc-diario){display:none}
      .otc-lab p{margin:5px 0;color:var(--apoio);font-size:11px}
      .otc-campos{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px}
      .otc-lab input,.otc-lab select{display:block;width:100%;box-sizing:border-box;padding:4px;border:1px solid var(--linha);border-radius:4px;
        background:#172632;color:var(--texto);font:inherit}
      .otc-candidatos{margin:4px 0}
      .otc-marcar{width:100%}
      .otc-pendente,.otc-grupo{margin-top:6px;padding:5px;border:1px solid var(--linha);border-radius:4px;font-size:11px}
      .otc-apurar{display:flex;align-items:end;gap:5px;margin-top:4px}
      .otc-apurar label{flex:1;min-width:0}
      .otc-resumo{margin-top:6px}
    </style>
    <div class="card"><div class="topo"><span class="marca">MNEME</span><span class="controles"><button class="pares" title="escolher paridade">Todas ▾</button><button class="som" title="desativar som" aria-pressed="true">🔔</button><button class="graf" title="leitura no gráfico">📈</button><button class="min" title="minimizar">–</button></span></div>
      <nav class="modo" aria-label="Modo do painel"><button class="sinais-aba" aria-controls="mneme-corpo" aria-pressed="true">Sinais</button>${CORRETORA === "quotex" ? '<button class="scan-toggle" aria-controls="mneme-scan" aria-pressed="false">Scan</button>' : ""}<button class="hist" aria-controls="mneme-corpo" aria-pressed="false">Histórico</button></nav>
      <div class="seletor" hidden></div><section class="painel-scan" id="mneme-scan" aria-label="Scan de engolfo" hidden></section><div class="corpo" id="mneme-corpo"></div></div>`;
  const card = raiz.querySelector(".card"), corpo = raiz.querySelector(".corpo");
  const painelScan = raiz.querySelector(".painel-scan");
  let conferirRotaScan = () => {};
  const limparScan = CORRETORA === "quotex" ? montarScan() : () => {};
  const botaoMin = raiz.querySelector(".topo .min");
  botaoMin.setAttribute("aria-expanded", "true");
  botaoMin.onclick = () => {
    limparScan();
    const minimo = card.classList.toggle("min");
    botaoMin.setAttribute("aria-expanded", String(!minimo));
    botaoMin.title = minimo ? "expandir" : "minimizar";
    botaoMin.textContent = minimo ? "+" : "–";
  };
  raiz.querySelector(".topo .graf").onclick = () => {
    // Com o gráfico da corretora na tela, o MNEME desenha em cima das velas dela; sem ele, abre a camada própria.
    const T = globalThis.MnemeTela, G = globalThis.MnemeGrafico;
    if (T && T.temGrafico()) T.alternar(); else if (G) G.alternar();
  };

  function montarScan() {
    const painel = painelScan;
    const opcoes = '<option value="">Escolher</option><option value="5">5 s</option><option value="10">10 s</option><option value="30">30 s</option>';
    painel.innerHTML = `
      <div class="scan-campos">
        <label>Vela no gráfico <select class="scan-periodo">${opcoes}</select></label>
        <button class="scan-rodar" type="button" disabled>Scan · 5 min</button>
      </div>
      <div class="scan-resultado" role="status">
        <div class="scan-leitura"><strong></strong><span class="scan-duracao" hidden></span></div>
        <div class="scan-detalhe"></div>
        <progress class="scan-progresso" max="100" aria-label="Cobertura do corpo anterior" hidden></progress>
      </div><details class="otc-lab"></details>`;
    const periodo = painel.querySelector(".scan-periodo");
    const botao = painel.querySelector(".scan-rodar"), resultado = painel.querySelector(".scan-resultado");
    const titulo = resultado.querySelector("strong"), duracao = resultado.querySelector(".scan-duracao");
    const detalhe = resultado.querySelector(".scan-detalhe"), progresso = resultado.querySelector("progress");
    const O = globalThis.MnemeOtc;
    const emDemo = () => O.modoDaRota(location.pathname) === "demo";
    const laboratorio = painel.querySelector(".otc-lab");
    const otc = globalThis.MnemeOtcPainel.montar(laboratorio, { periodo, emDemo, invalidar: limpar, mostrar, esc });
    let leitura = 0, validade, encerrarAnimacao, ultimaRota;
    conferirRotaScan = () => { if (ultimaRota !== location.pathname) limpar(); };

    function mostrar(texto, { mensagem = "", lado = 0, segundos = 0, cobertura } = {}) {
      titulo.textContent = texto;
      detalhe.textContent = mensagem;
      duracao.textContent = segundos ? `${segundos} s` : "";
      duracao.hidden = !segundos;
      progresso.hidden = cobertura === undefined;
      if (cobertura !== undefined) progresso.value = cobertura;
      resultado.dataset.lado = String(lado);
    }

    function limpar() {
      leitura++;
      clearTimeout(validade);
      otc.limpar();
      encerrarAnimacao?.();
      encerrarAnimacao = undefined;
      const rota = location.pathname, modo = O.modoDaRota(rota);
      if (ultimaRota !== rota) { ultimaRota = rota; otc.mostrarModo(modo); }
      botao.disabled = !periodo.value || !modo;
      if (!modo) { mostrar("Abra o gráfico", { mensagem: "O Scan funciona nas telas de negociação da Quotex." }); return; }
      const conta = modo === "demo" ? "Demo" : "Conta real · observação";
      mostrar("Pronto para ler", { mensagem: `${conta} · informe o período e deixe o gráfico ao vivo.` });
    }

    periodo.onchange = limpar;
    document.addEventListener("visibilitychange", limpar);
    // Tirar o foco do painel para mexer no gráfico invalida a leitura anterior.
    window.addEventListener("pointerdown", (e) => { if (e.target !== host && !painel.hidden) limpar(); }, true);
    window.addEventListener("wheel", (e) => { if (e.target !== host && !painel.hidden) limpar(); }, { capture: true, passive: true });
    botao.onclick = async () => {
      limpar();
      if (document.hidden || botao.disabled) return;
      const id = leitura, segundos = Number(periodo.value), rota = location.href;
      const iniciou = performance.now();
      botao.disabled = true;
      mostrar("Lendo o gráfico…");
      try {
        const velas = await globalThis.MnemeTela.capturarVelas();
        if (id !== leitura) return;
        if (document.hidden || rota !== location.href || performance.now() - iniciou > 1000) {
          mostrar("Leitura desatualizada", { mensagem: "Clique em Scan de novo." });
          return;
        }
        encerrarAnimacao = globalThis.MnemeTela.animarScan();
        if (!velas?.length) { mostrar("Gráfico ilegível", { mensagem: "Abra a visualização de velas." }); return; }
        const r = laboratorio.open ? otc.ler(velas, segundos) : globalThis.MnemeVisao.scanEngolfo(velas, segundos);
        if (r.estado === "poucas_velas") { mostrar("Poucas velas visíveis", { mensagem: `${velas.length} de ${r.necessarias} velas. Diminua o zoom do gráfico.` }); return; }
        if (r.estado === "lacuna") { mostrar("Leitura com lacunas", { mensagem: "Amplie um pouco as velas mantendo 5 min visíveis." }); return; }
        if (r.estado === "periodo_invalido") { mostrar("Selecione o período do gráfico."); return; }
        if (laboratorio.open) {
          validade = setTimeout(() => {
            otc.limpar();
            mostrar("Leitura expirou", { mensagem: "Clique em Scan para atualizar." });
          }, globalThis.MnemeOtc.VALIDADE_MS);
          return;
        }
        const contexto = `Estrutura visual: ${r.estrutura}`;
        if (r.estado === "sem_engolfo") {
          mostrar(emDemo() ? "Sem entrada" : "Sem padrão", { mensagem: `Sem engolfo visível · ${contexto}` });
          return;
        }
        if (r.expiracaoDemo) {
          if (emDemo()) {
            const acao = r.direcao > 0 ? "▲ Compra" : "▼ Venda";
            mostrar(acao, { segundos: r.expiracaoDemo, lado: r.direcao, mensagem: "Expiração demo · 1 vela · engolfo provisório" });
          } else {
            mostrar(O.rotuloVies(r.direcao), { lado: r.direcao, mensagem: "Conta real · engolfo provisório na vela aberta" });
          }
        } else {
          const direcao = r.direcao > 0 ? "alta" : "baixa";
          mostrar("Engolfo em formação", { cobertura: r.cobertura, mensagem: `${direcao} · ${r.cobertura}% do corpo · faça outro scan` });
        }
        // A direção é uma observação pontual e envelhece antes da expiração escolhida para o teste.
        validade = setTimeout(() => mostrar("Leitura expirou", { mensagem: "Clique em Scan para atualizar." }), 3000);
      } catch {
        if (id === leitura) mostrar("Falha na leitura", { mensagem: "Atualize a aba e tente de novo." });
      } finally {
        if (id === leitura) botao.disabled = false;
      }
    };
    return limpar;
  }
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
      if (r && !r.erro && painelScan.hidden && !card.classList.contains("min")) {
        pares = Array.isArray(r.pares) ? r.pares : [];
        mostrarPares();
        seletor.hidden = false;
      }
    });
  };
  enviar({ tipo: "configuracao" }, (r) => { ativoSelecionado = r && r.ativo ? r.ativo : ""; mostrarPares(); });

  let historicoAberto = false, historico = null, erroHistorico = "";
  const botoesVista = {
    sinais: raiz.querySelector(".sinais-aba"),
    scan: raiz.querySelector(".scan-toggle"),
    historico: raiz.querySelector(".hist"),
  };
  function selecionarVista(vista) {
    historicoAberto = vista === "historico";
    painelScan.hidden = vista !== "scan";
    corpo.hidden = botaoPares.hidden = vista === "scan";
    seletor.hidden = true;
    limparScan();
    for (const [nome, botao] of Object.entries(botoesVista)) {
      botao?.setAttribute("aria-pressed", String(nome === vista));
    }
    if (historicoAberto) buscarHistorico();
    desenhar();
  }
  for (const [nome, botao] of Object.entries(botoesVista)) {
    if (botao) botao.onclick = () => selecionarVista(nome);
  }

  // Arrastar pelo topo.
  let arrasto = null;
  raiz.querySelector(".topo").addEventListener("mousedown", (e) => {
    if (e.target.closest("button")) return;
    arrasto = { x: e.clientX, y: e.clientY, r: parseInt(host.style.right), b: parseInt(host.style.bottom) };
  });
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
    conferirRotaScan();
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
