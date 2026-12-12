(function () {
  const O = globalThis.MnemeOtc;
  const sentido = (lado) => lado === 1 ? "▲ Compra" : lado === -1 ? "▼ Venda" : "Sem entrada";
  const pct = new Intl.NumberFormat("pt-BR", { style: "percent", maximumFractionDigits: 1 });
  const unidades = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 3, signDisplay: "exceptZero" });
  const hora = new Intl.DateTimeFormat("pt-BR", { timeStyle: "medium" });

  function montar(container, { periodo, emDemo, invalidar, mostrar, esc }) {
    container.innerHTML = `
      <summary>Estudo OTC demo</summary>
      <p class="otc-ajuda">Preencha antes do Scan. Marque o teste antes da entrada manual na Quotex.</p>
      <div class="otc-campos">
        <label>Ativo OTC <input class="otc-ativo" placeholder="EUR/USD" maxlength="38"></label>
        <label>Payout % <input class="otc-payout" placeholder="85" inputmode="decimal" maxlength="6"></label>
        <label>Estratégia <select class="otc-estrategia">${Object.entries(O.ESTRATEGIAS).map(([k, v]) =>
          `<option value="${k}">${v}</option>`).join("")}</select></label>
        <label>Expiração <select class="otc-expira"><option value="5">5 s</option><option value="10">10 s</option><option value="30" selected>30 s</option></select></label>
      </div>
      <div class="otc-candidatos"></div>
      <button class="otc-marcar scan-rodar" type="button" disabled>Marcar teste demo</button>
      <p class="otc-status" role="status"></p>
      <div class="otc-diario"></div>`;
    const buscar = (seletor) => container.querySelector(seletor);
    const ativo = buscar(".otc-ativo"), payout = buscar(".otc-payout"), estrategia = buscar(".otc-estrategia");
    const expira = buscar(".otc-expira"), candidatos = buscar(".otc-candidatos"), marcar = buscar(".otc-marcar");
    const status = buscar(".otc-status"), diario = buscar(".otc-diario");
    let atual, timer, consultando = 0, gravando = false;

    function mostrarModo(modo) {
      container.hidden = !modo;
      container.dataset.modo = modo || "";
      buscar("summary").textContent = modo === "demo" ? "Estudo OTC demo" : "Padrões visuais OTC";
      buscar(".otc-ajuda").textContent = modo === "demo"
        ? "Preencha antes do Scan. Marque o teste antes da entrada manual na Quotex."
        : "Conta real · leitura do gráfico para observação.";
      if (modo !== "demo") {
        clearTimeout(timer);
        consultando++;
      } else if (container.open) {
        atualizar();
      }
    }

    function limpar() {
      atual = null;
      marcar.disabled = true;
      candidatos.replaceChildren();
    }

    function config() {
      return O.configuracao({ ativo: ativo.value, payout: payout.value, estrategia: estrategia.value,
        periodo: Number(periodo.value), expiracao: Number(expira.value) });
    }

    function ler(velas, segundos) {
      const r = O.avaliar(velas, segundos);
      if (r.estado !== "ok") return r;
      const demo = emDemo(), rotulo = demo ? sentido : O.rotuloVies;
      candidatos.innerHTML = Object.entries(r.candidatos).map(([id, lado]) =>
        `<div class="linha"><span>${O.ESTRATEGIAS[id]}</span><strong>${rotulo(lado)}</strong></div>`).join("");
      if (!demo) {
        const identificados = Object.values(r.candidatos).filter(Boolean).length;
        mostrar(identificados ? "Padrões identificados" : "Sem padrão completo", {
          mensagem: identificados ? "Veja o viés de cada padrão OTC abaixo." : "Nenhum dos padrões OTC se completou nesta leitura.",
        });
        return r;
      }
      const lado = r.candidatos[estrategia.value], c = config();
      if (lado) {
        mostrar(sentido(lado), { lado, segundos: Number(expira.value),
          mensagem: `Demo OTC · ${O.ESTRATEGIAS[estrategia.value]}` });
        if (c) {
          atual = { config: c, direcao: lado, lidoEm: Date.now(), relogio: performance.now(), rota: location.href };
          marcar.disabled = gravando;
        } else {
          status.textContent = "Informe o ativo OTC e o payout para marcar o teste.";
        }
      } else {
        const cobertura = estrategia.value === "engolfo_aberto" ? r.coberturaAberta : null;
        mostrar(cobertura === null ? "Sem entrada" : "Engolfo em formação", {
          mensagem: cobertura === null ? O.ESTRATEGIAS[estrategia.value] : `${cobertura}% do corpo anterior`,
          cobertura: cobertura ?? undefined,
        });
      }
      return r;
    }

    async function pedido(msg) {
      const resposta = await chrome.runtime.sendMessage(msg);
      if (!resposta || resposta.erro) throw new Error(resposta?.erro || "O diário local não respondeu.");
      return resposta;
    }

    async function atualizar() {
      clearTimeout(timer);
      if (!container.open || !emDemo()) return;
      const idConsulta = ++consultando;
      try {
        const { registros } = await pedido({ tipo: "otc_listar" });
        if (idConsulta !== consultando || !container.open) return;
        const agora = Date.now();
        const pendentes = registros.filter((r) => !r.resultado).sort((a, b) => a.entradaEm - b.entradaEm);
        const proximo = pendentes.reduce((maisCedo, r) => r.expiraEm > agora ? Math.min(maisCedo, r.expiraEm) : maisCedo, Infinity);
        diario.innerHTML = pendentes.map((r) =>
          `<form class="otc-pendente" data-id="${esc(r.id)}"><strong>${esc(r.ativo)} · ${r.expiracao} s</strong>
            <div>${O.ESTRATEGIAS[r.estrategia]} · ${sentido(r.direcao)} · ${(r.atrasoMs / 1000).toFixed(2)} s até marcação</div>
            <div>Marcado às ${hora.format(r.entradaEm)} · payout ${r.payout}%</div>
            <div class="otc-apurar">
            <label>Resultado
              <select name="resultado" required ${r.expiraEm > agora ? "disabled" : ""}>
                <option value="">${r.expiraEm > agora ? "Aguardando expiração" : "Escolher"}</option>
                ${Object.entries(O.RESULTADOS).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}
              </select>
            </label><button class="scan-rodar" type="submit" ${r.expiraEm > agora ? "disabled" : ""}>Salvar</button>
            </div></form>`).join("")
          + '<div class="otc-resumo"><strong>Placar local · OTC demo</strong>'
          + (O.placar(registros).map((g) => `<div class="otc-grupo"><strong>${O.ESTRATEGIAS[g.estrategia]} · ${esc(g.ativo)}</strong>
            <div>Vela ${g.periodo} s · expiração ${g.expiracao} s</div>
            <div>${g.ganhos} G · ${g.perdas} P · ${g.empates} E · ${g.pendentes} pend. · ${g.inconclusivos} inc.</div>
            <div>Acerto ${g.taxa === null ? "—" : pct.format(g.taxa)} · saldo ${unidades.format(g.pnl)} u
              · média ${g.expectativa === null ? "—" : unidades.format(g.expectativa) + " u"}</div>
            <div title="Baseado no payout médio dos ganhos e perdas; empates ficam fora.">Equilíbrio estimado ${g.pontoEquilibrio === null ? "—" : pct.format(g.pontoEquilibrio)}</div></div>`).join("") || "<p>Sem testes registrados.</p>")
          + "</div>";
        if (Number.isFinite(proximo)) timer = setTimeout(atualizar, proximo - agora + 25);
      } catch (erro) {
        if (idConsulta === consultando) status.textContent = erro.message;
      }
    }

    diario.onsubmit = async (evento) => {
      evento.preventDefault();
      const form = evento.target, id = form.dataset.id, resultado = form.elements.resultado.value;
      if (!id || !resultado || !emDemo()) return;
      form.querySelector("button").disabled = true;
      try {
        await pedido({ tipo: "otc_apurar", id, resultado });
        status.textContent = "Resultado salvo.";
      } catch (erro) {
        status.textContent = erro.message;
      } finally { await atualizar(); }
    };
    marcar.onclick = async () => {
      const teste = atual, entradaEm = Date.now();
      if (!teste || gravando || !emDemo() || document.hidden || teste.rota !== location.href ||
          performance.now() - teste.relogio > O.VALIDADE_MS) { limpar(); return; }
      gravando = true;
      limpar();
      try {
        await pedido({ tipo: "otc_entrada", config: teste.config, direcao: teste.direcao, lidoEm: teste.lidoEm,
          entradaEm, id: crypto.randomUUID() });
        status.textContent = "Teste marcado. Após a expiração, informe o resultado.";
      } catch (erro) {
        status.textContent = erro.message;
      } finally {
        gravando = false;
        await atualizar();
      }
    };
    container.ontoggle = () => { invalidar(); atualizar(); };
    container.querySelector(".otc-campos").addEventListener("input", () => { status.textContent = ""; invalidar(); });
    return { ler, limpar, mostrarModo };
  }

  globalThis.MnemeOtcPainel = { montar };
})();
