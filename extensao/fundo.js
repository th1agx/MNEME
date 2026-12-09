// MNEME Sinais: o processo de fundo. É o único que fala com o MNEME (pelo túnel SSH); a página da corretora nunca recebe a chave.
const SITE_PADRAO = "http://127.0.0.1:8787"; // o túnel SSH até a VPS (colaborar/tunel-sinais.sh)
const FILTRO_VERSAO = 2;
if (typeof importScripts === "function") importScripts("otc.js");

let filaOtc = Promise.resolve();
function pedidoOtc(pedido, remetente) {
  const trabalho = filaOtc.then(async () => {
    const O = globalThis.MnemeOtc;
    const url = new URL(remetente.url);
    if (remetente.id !== chrome.runtime.id || url.protocol !== "https:" ||
        !/(^|\.)(quotex\.com|qxbroker\.com)$/.test(url.hostname) || !/(^|\/)demo-trade(\/|$)/.test(url.pathname)) {
      return { erro: "O estudo OTC funciona na Quotex demo." };
    }
    const local = chrome.storage.local;
    if (pedido.tipo === "otc_listar") {
      const dados = await local.get(null);
      return { registros: Object.entries(dados).filter(([chave]) => chave.startsWith(O.PREFIXO)).map(([, valor]) => valor) };
    }
    if (pedido.tipo === "otc_entrada") {
      const { config, direcao, lidoEm, entradaEm, id } = pedido;
      const registro = O.entrada(config ?? {}, direcao, lidoEm, entradaEm, id);
      if (!registro) return { erro: "Entrada demo inválida." };
      const chave = O.PREFIXO + registro.id;
      const salvo = (await local.get(chave))[chave];
      if (salvo) {
        const igual = Object.entries(registro).every(([k, v]) => k === "resultado" || salvo[k] === v);
        return igual ? { ok: true } : { erro: "Já existe outro teste com este identificador." };
      }
      const agora = Date.now();
      if (entradaEm > agora || agora - entradaEm > O.VALIDADE_MS) {
        return { erro: "Entrada demo inválida ou desatualizada. Faça outro Scan." };
      }
      await local.set({ [chave]: registro });
      return { ok: true };
    }
    if (pedido.tipo === "otc_apurar" && /^[a-f0-9-]{36}$/i.test(pedido.id)) {
      const chave = O.PREFIXO + pedido.id;
      const registro = (await local.get(chave))[chave];
      if (registro?.resultado && registro.resultado === pedido.resultado) return { ok: true };
      const apurado = O.apurar(registro, pedido.resultado, Date.now());
      if (!apurado) return { erro: "Aguarde a expiração ou confira se o resultado já foi salvo." };
      await local.set({ [chave]: apurado });
      return { ok: true };
    }
    return { erro: "Pedido de estudo inválido." };
  });
  filaOtc = trabalho.catch(() => {});
  return trabalho;
}

async function config() {
  const c = await chrome.storage.local.get(["site", "chave", "ativo", "filtro_versao"]);
  // O seletor passou a iniciar em Todas; limpa uma escolha herdada só nesta migração.
  const ativo = c.filtro_versao === FILTRO_VERSAO ? String(c.ativo || "").trim() : "";
  if (c.filtro_versao !== FILTRO_VERSAO) await chrome.storage.local.set({ ativo, filtro_versao: FILTRO_VERSAO });
  return { site: (c.site || SITE_PADRAO).replace(/\/$/, ""), chave: c.chave || "", ativo };
}

globalThis.MnemeFundo = { config }; // contrato pequeno para testar a migração da preferência sem rede.

// Uma URL salva nas opções pode ficar velha (por exemplo, depois de trocar de
// computador). Nesse caso a extensão tenta uma vez o túnel local padrão. Não
// faz fallback para respostas HTTP: 401/500 precisam aparecer para a pessoa,
// pois indicam chave inválida ou problema no MNEME, não um endereço antigo.
async function requisicao(site, caminho, opcoes) {
  const destinos = site === SITE_PADRAO ? [SITE_PADRAO] : [site, SITE_PADRAO];
  let ultimoErro;
  for (const destino of destinos) {
    try {
      return await fetch(`${destino}${caminho}`, opcoes);
    } catch (erro) {
      ultimoErro = erro;
    }
  }
  throw ultimoErro || new Error("sem conexão com o MNEME");
}

// Preço ao vivo da vela que está se formando, da API pública da Binance (sem chave). Só cripto por enquanto.
async function velaAoVivo(ativo, candle) {
  if (!/USDT$/.test(ativo)) return { erro: "sem preço ao vivo para este ativo" };
  const r = await fetch(`https://api.binance.com/api/v3/klines?symbol=${ativo}&interval=${candle}m&limit=1`, { cache: "no-store" });
  if (!r.ok) return { erro: `Binance respondeu ${r.status}` };
  const [k] = await r.json();
  return { t: new Date(k[0]).toISOString(), ab: +k[1], max: +k[2], min: +k[3], fe: +k[4], agora: Date.now() };
}

chrome.runtime.onMessage.addListener((pedido, remetente, responder) => {
  if (typeof pedido?.tipo === "string" && pedido.tipo.startsWith("otc_")) {
    pedidoOtc(pedido, remetente).then(responder, () => responder({ erro: "Falha no diário OTC local." }));
    return true;
  }
  if (pedido.tipo === "ao_vivo") {
    velaAoVivo(String(pedido.ativo || ""), Number(pedido.candle) || 5).then(responder).catch(() => responder({ erro: "sem conexão com a Binance" }));
    return true;
  }
  (async () => {
    const { site, chave, ativo } = await config();
    if (pedido.tipo === "configuracao") return responder({ ativo });
    if (pedido.tipo === "selecionar_ativo") {
      await chrome.storage.local.set({ ativo: String(pedido.ativo || "").trim(), filtro_versao: FILTRO_VERSAO });
      return responder({ ok: true });
    }
    if (!chave) return responder({ erro: "Configure a chave nas opções da extensão." });
    try {
      if (pedido.tipo === "sinais") {
        const paridade = ativo ? `?ativo=${encodeURIComponent(ativo)}` : "";
        const r = await requisicao(site, `/api/sinais${paridade}`, { headers: { "x-mneme-chave": chave }, cache: "no-store" });
        return responder(r.ok ? await r.json() : { erro: `MNEME respondeu ${r.status}` });
      }
      if (pedido.tipo === "pares") {
        const r = await requisicao(site, "/api/pares", { headers: { "x-mneme-chave": chave }, cache: "no-store" });
        return responder(r.ok ? await r.json() : { erro: `MNEME respondeu ${r.status}` });
      }
      if (pedido.tipo === "historico") {
        const paridade = ativo ? `?ativo=${encodeURIComponent(ativo)}` : "";
        const r = await requisicao(site, `/api/historico${paridade}`, { headers: { "x-mneme-chave": chave }, cache: "no-store" });
        return responder(r.ok ? await r.json() : { erro: `MNEME respondeu ${r.status}` });
      }
      if (pedido.tipo === "leitura") {
        const paridade = ativo ? `?ativo=${encodeURIComponent(ativo)}` : "";
        const r = await requisicao(site, `/api/leitura${paridade}`, { headers: { "x-mneme-chave": chave }, cache: "no-store" });
        return responder(r.ok ? await r.json() : { erro: `MNEME respondeu ${r.status}` });
      }
      if (pedido.tipo === "entrada") {
        const r = await requisicao(site, "/api/sinais/entrada", { method: "POST", headers: { "x-mneme-chave": chave, "content-type": "application/json" },
          body: JSON.stringify(pedido.entrada) });
        return responder(r.ok ? { ok: true } : { erro: `MNEME respondeu ${r.status}` });
      }
      responder({ erro: "pedido desconhecido" });
    } catch (e) {
      responder({ erro: "sem conexão: o túnel SSH está ligado?" });
    }
  })();
  return true; // resposta assíncrona
});
