// Experimento visual em demo. A última vela aparente só entra na referência em formação.
(function () {
  const ESTRATEGIAS = {
    engolfo_aberto: "Engolfo aberto",
    engolfo_fechado: "Engolfo confirmado",
    rejeicao: "Rejeição nas bordas",
    reteste: "Rompimento + reteste",
  };
  const SEGUNDOS = [5, 10, 30];
  const RESULTADOS = { ganho: "Ganho", perda: "Perda", empate: "Empate devolvido", inconclusivo: "Inconclusivo" };
  const VALIDADE_MS = 3000;
  const PREFIXO = "mneme-otc:v1:";

  function idValido(id) {
    return typeof id === "string" && /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(id);
  }

  function modoDaRota(caminho) {
    const tela = /^\/(?:[a-z]{2}(?:[-_][a-z]{2})?\/)?(demo-trade|trade)\/?$/i.exec(caminho)?.[1]?.toLowerCase();
    return tela === "demo-trade" ? "demo" : tela === "trade" ? "observacao" : null;
  }

  function rotuloVies(lado) {
    return lado === 1 ? "Viés de alta" : lado === -1 ? "Viés de baixa" : "Sem padrão";
  }

  // Y cresce para baixo na imagem. Um pixel inteiro além do nível evita tratar um toque como ruptura.
  function contexto(base, seguinte) {
    const V = globalThis.MnemeVisao;
    const { topos, fundos } = V.pivos([...base, seguinte], 1);
    if (topos.length < 2 || fundos.length < 2) return null;
    return { regime: V.estruturaDe(topos, fundos), topo: Math.min(...base.map((v) => v.max)),
      fundo: Math.max(...base.map((v) => v.min)) };
  }

  function rejeicao(vela, faixa) {
    if (faixa?.regime !== "lateral" || vela.fe <= faixa.topo + 1 || vela.fe >= faixa.fundo - 1) return 0;
    const rompeTopo = vela.max < faixa.topo - 1, rompeFundo = vela.min > faixa.fundo + 1;
    if (rompeTopo === rompeFundo) return 0;
    return rompeFundo && vela.fe < vela.ab ? 1 : rompeTopo && vela.fe > vela.ab ? -1 : 0;
  }

  function reteste(rompimento, vela, faixa) {
    if (!faixa) return 0;
    const { topo, fundo, regime } = faixa;
    const alta = regime === "alta" && rompimento.ab >= topo && rompimento.fe < topo - 1 &&
      Math.abs(vela.min - topo) <= 1 && vela.fe < topo - 1;
    const baixa = regime === "baixa" && rompimento.ab <= fundo && rompimento.fe > fundo + 1 &&
      Math.abs(vela.max - fundo) <= 1 && vela.fe > fundo + 1;
    return alta ? 1 : baixa ? -1 : 0;
  }

  function avaliar(velas, periodo) {
    const V = globalThis.MnemeVisao;
    const leitura = V.janelaScan(velas, periodo);
    if (leitura.estado !== "ok") return leitura;
    const { janela, necessarias } = leitura;
    const [rompimento, ultimaFechada, atual] = janela.slice(-3);
    const aberta = V.engolfoEntre(ultimaFechada, atual);
    const fechada = V.engolfoEntre(rompimento, ultimaFechada);
    return { estado: "ok", necessarias, candidatos: {
      engolfo_aberto: aberta.estado === "engolfou" ? aberta.direcao : 0,
      engolfo_fechado: fechada.estado === "engolfou" ? fechada.direcao : 0,
      rejeicao: rejeicao(ultimaFechada, contexto(janela.slice(0, -2), ultimaFechada)),
      reteste: reteste(rompimento, ultimaFechada, contexto(janela.slice(0, -3), rompimento)),
    }, coberturaAberta: aberta.estado === "formando" ? aberta.cobertura : null };
  }

  function configuracao({ ativo, payout, estrategia, periodo, expiracao }) {
    const nome = String(ativo ?? "").trim().toUpperCase().replace(/\s*\(OTC\)$|\s+OTC$/u, "").trim()
      .replace(/\s*\/\s*/g, "/").replace(/\s+/g, " ");
    const texto = String(payout ?? "").trim().replace(/\s*%$/, "").trim().replace(",", ".");
    const percentual = /^\d{1,3}(?:\.\d{1,2})?$/.test(texto) ? Number(texto) : NaN;
    if (!/^[A-Z0-9][A-Z0-9 ./_-]{1,31}$/u.test(nome) || !Number.isFinite(percentual) || percentual <= 0 || percentual > 100 ||
        !Object.hasOwn(ESTRATEGIAS, estrategia) || !SEGUNDOS.includes(periodo) || !SEGUNDOS.includes(expiracao)) return null;
    return { ativo: nome + " (OTC)", payout: percentual, estrategia, periodo, expiracao };
  }

  function entrada(config, direcao, lidoEm, entradaEm, id) {
    const c = configuracao(config);
    const atrasoMs = entradaEm - lidoEm;
    if (!c || ![-1, 1].includes(direcao) || !Number.isSafeInteger(lidoEm) || !Number.isSafeInteger(entradaEm) ||
        lidoEm < 0 || !Number.isSafeInteger(entradaEm + c.expiracao * 1000) ||
        !(atrasoMs >= 0 && atrasoMs <= VALIDADE_MS) || !idValido(id)) return null;
    return { ...c, id, direcao, lidoEm, entradaEm, atrasoMs, expiraEm: entradaEm + c.expiracao * 1000, resultado: null };
  }

  function apurar(registro, resultado, agora) {
    if (!registro || registro.resultado || !Object.hasOwn(RESULTADOS, resultado) ||
        !Number.isSafeInteger(registro.expiraEm) || !Number.isSafeInteger(agora) || agora < registro.expiraEm) return null;
    return { ...registro, resultado, apuradoEm: agora };
  }

  function placar(registros) {
    const grupos = new Map();
    for (const r of registros) {
      const chave = [r.estrategia, r.ativo, r.periodo, r.expiracao].join("|");
      const g = grupos.get(chave) ?? { estrategia: r.estrategia, ativo: r.ativo, periodo: r.periodo, expiracao: r.expiracao,
        ganhos: 0, perdas: 0, empates: 0, pendentes: 0, inconclusivos: 0, pnl: 0, somaPayout: 0 };
      if (["ganho", "perda"].includes(r.resultado)) g.somaPayout += r.payout / 100;
      if (r.resultado === "ganho") { g.ganhos++; g.pnl += r.payout / 100; }
      else if (r.resultado === "perda") { g.perdas++; g.pnl--; }
      else if (r.resultado === "empate") g.empates++;
      else if (r.resultado === "inconclusivo") g.inconclusivos++;
      else g.pendentes++;
      grupos.set(chave, g);
    }
    return [...grupos.values()].map((g) => {
      const decididas = g.ganhos + g.perdas;
      const apuradas = decididas + g.empates;
      const payoutMedio = decididas ? g.somaPayout / decididas : null;
      return { ...g, taxa: decididas ? g.ganhos / decididas : null, expectativa: apuradas ? g.pnl / apuradas : null,
        pontoEquilibrio: payoutMedio === null ? null : 1 / (1 + payoutMedio) };
    });
  }

  globalThis.MnemeOtc = { ESTRATEGIAS, RESULTADOS, VALIDADE_MS, PREFIXO, idValido, modoDaRota, rotuloVies,
    avaliar, configuracao, entrada, apurar, placar };
})();
