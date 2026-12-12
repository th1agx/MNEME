import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { describe, expect, it } from "vitest";

type Vela = { x: number; lado: number; ab: number; fe: number; max: number; min: number };
type Resposta = { ok?: boolean; erro?: string; registros?: unknown[] };
type Estrategia = "engolfo_fechado" | "engolfo_aberto" | "reteste" | "rejeicao";
type Registro = { estrategia: Estrategia; ativo: string; periodo: number; expiracao: number; payout: number; resultado: string | null };
type Responder = (resposta: Resposta) => void;
type Remetente = { id: string; url: string };
type Listener = (pedido: object, remetente: Remetente, responder: Responder) => unknown;
const fonte = (nome: string) => readFileSync(new URL(`../extensao/${nome}.js`, import.meta.url), "utf8");

function sessao() {
  const dados: Record<string, unknown> = {};
  let agora = 10_000;
  let listener: Listener | undefined;
  const base = {
    URL,
    Date: { now: () => agora },
    chrome: { runtime: { id: "teste", onMessage: { addListener: (fn: Listener) => { listener = fn; } } },
      storage: { local: { get: async (key: string | null) => key === null ? { ...dados } : { [key]: dados[key] },
        set: async (valores: object) => { Object.assign(dados, valores); } } } },
    MnemeOtc: undefined as { avaliar(v: Vela[], p: number): { candidatos?: Partial<Record<Estrategia, number>> };
      placar(r: Registro[]): unknown[]; modoDaRota(caminho: string): string | null; rotuloVies(lado: number): string } | undefined,
  };
  const ctx = Object.assign(base, { importScripts: (nome: string) => {
    expect(nome).toBe("otc.js");
    runInNewContext(fonte("otc"), base);
  } });
  for (const nome of ["visao", "fundo"]) runInNewContext(fonte(nome), ctx);
  if (!ctx.MnemeOtc || !listener) throw new Error("Extensão não carregada no teste");
  const receber = listener;
  const enviar = (pedido: object, url = "https://quotex.com/pt/demo-trade") =>
    new Promise<Resposta>((responder) => receber(pedido, { id: "teste", url }, responder));
  return { O: ctx.MnemeOtc, enviar, avancar: (ms: number) => { agora += ms; } };
}

function vela(y: number, i: number): Vela {
  return { x: i * 10, lado: 1, ab: y + 3, fe: y - 3, max: y - 10, min: y + 10 };
}

function espelhar(velas: Vela[]): Vela[] {
  return velas.map((v) => ({ ...v, lado: -v.lado, ab: 400 - v.ab, fe: 400 - v.fe, max: 400 - v.min, min: 400 - v.max }));
}

describe("estudo visual OTC de 30 segundos", () => {
  it("confirma engolfo pelas duas velas fechadas e mantém a aberta como referência separada", () => {
    const { O } = sessao();
    const velas = [
      ...Array.from({ length: 8 }, (_, i) => vela(150, i)),
      { ...vela(140, 8), lado: -1, ab: 135, fe: 145 },
      { ...vela(140, 9), ab: 145, fe: 132 },
      vela(140, 10),
    ];
    expect(O.avaliar(velas, 30).candidatos).toMatchObject({ engolfo_fechado: 1, engolfo_aberto: 0 });
    expect(O.avaliar(espelhar(velas), 30).candidatos?.engolfo_fechado).toBe(-1);
  });

  it("lê a rejeição só quando o preço volta para dentro da faixa lateral", () => {
    const { O } = sessao();
    const contexto = [130, 150, 110, 160, 132, 151, 117, 155, 133].map(vela);
    const rejeitou = { ...vela(160, 9), ab: 164, fe: 157, max: 153, min: 176 };
    const ficouFora = { ...rejeitou, fe: 174 };
    const aberta = vela(155, 10);
    expect(O.avaliar([...contexto, rejeitou, aberta], 30).candidatos?.rejeicao).toBe(1);
    expect(O.avaliar(espelhar([...contexto, rejeitou, aberta]), 30).candidatos?.rejeicao).toBe(-1);
    expect(O.avaliar([...contexto, ficouFora, aberta], 30).candidatos?.rejeicao).toBe(0);
  });

  it("exige rompimento anterior e reteste fechado, nos dois lados", () => {
    const { O } = sessao();
    const contexto = [150, 175, 135, 160, 120, 145, 110, 128].map(vela);
    const rompeu = { ...vela(90, 8), ab: 105, fe: 80, max: 70, min: 110 };
    const reteste = { ...vela(90, 9), ab: 90, fe: 85, max: 80, min: 100 };
    const aberta = vela(95, 10);
    expect(O.avaliar([...contexto, rompeu, reteste, aberta], 30).candidatos?.reteste).toBe(1);
    expect(O.avaliar(espelhar([...contexto, rompeu, reteste, aberta]), 30).candidatos?.reteste).toBe(-1);
    expect(O.avaliar([...contexto, rompeu, { ...reteste, min: 91 }, aberta], 30).candidatos?.reteste).toBe(0);
  });
});

describe("diário manual OTC", () => {
  const id = "5eb2d205-5bfb-408f-bca3-ea48b95fbee3";
  const config = { ativo: "EUR/USD OTC", payout: 85, estrategia: "engolfo_fechado", periodo: 10, expiracao: 30 };
  const marca = { tipo: "otc_entrada", id, config, direcao: 1, lidoEm: 9500, entradaEm: 10_000 };
  const ganho = { tipo: "otc_apurar", id, resultado: "ganho" };

  it("distingue análise na conta real, operação demo e páginas fora do gráfico", () => {
    const { O } = sessao();
    expect(O.modoDaRota("/pt/trade")).toBe("observacao");
    expect(O.modoDaRota("/trade/")).toBe("observacao");
    expect(O.modoDaRota("/pt-br/demo-trade/")).toBe("demo");
    expect(O.modoDaRota("/pt/support/trade")).toBeNull();
    expect(O.modoDaRota("/pt/demo-trade/anything")).toBeNull();
    expect([1, -1, 0].map(O.rotuloVies)).toEqual(["Viés de alta", "Viés de baixa", "Sem padrão"]);
  });

  it("salva na rota demo sem túnel, aceita repetição idêntica e apura uma vez após a expiração", async () => {
    const { enviar, avancar } = sessao();
    expect(await enviar(marca, "https://quotex.com/pt/trade")).toHaveProperty("erro");
    expect(await enviar({ ...ganho, id: "------------------------------------" })).toHaveProperty("erro");
    expect(await enviar({ ...marca, id: "------------------------------------" })).toHaveProperty("erro");
    expect(await enviar({ ...marca, lidoEm: -1, entradaEm: 0 })).toHaveProperty("erro");
    expect(await enviar({ tipo: "otc_listar" }, "https://quotex.com/pt/trade")).toHaveProperty("erro");
    expect(await enviar({ ...marca, lidoEm: 6999 })).toHaveProperty("erro");
    expect(await enviar(marca)).toEqual({ ok: true });
    expect(await enviar(ganho)).toHaveProperty("erro");
    avancar(30_000);
    expect(await enviar(marca)).toEqual({ ok: true });
    expect(await enviar({ ...marca, direcao: -1 })).toHaveProperty("erro");
    expect(await enviar(ganho, "https://quotex.com/pt/trade")).toHaveProperty("erro");
    expect(await enviar(ganho)).toEqual({ ok: true });
    expect(await enviar(ganho)).toEqual({ ok: true });
    expect(await enviar({ ...ganho, resultado: "perda" })).toHaveProperty("erro");
    expect((await enviar({ tipo: "otc_listar" })).registros).toMatchObject([
      { id, ativo: "EUR/USD (OTC)", atrasoMs: 500, resultado: "ganho", expiraEm: 40_000 },
    ]);
  });

  it("separa períodos, usa payout no saldo e exclui empates do acerto", () => {
    const { O } = sessao();
    const base = { ...config, ativo: "EUR/USD (OTC)", estrategia: "engolfo_fechado" } as const;
    const registros = ["ganho", "perda", "empate", "inconclusivo", null].map((resultado) => ({ ...base, resultado }));
    expect(O.placar([...registros, { ...base, expiracao: 5, resultado: null }])).toMatchObject([
      { ganhos: 1, perdas: 1, empates: 1, pendentes: 1, inconclusivos: 1, taxa: 0.5, expectativa: expect.closeTo(-0.05), pontoEquilibrio: expect.closeTo(1 / 1.85) },
      { expiracao: 5, taxa: null, expectativa: null, pontoEquilibrio: null },
    ]);
  });

  it("agrupa o mesmo par digitado com espaços junto à barra", async () => {
    const { enviar } = sessao();
    expect(await enviar({ ...marca, config: { ...config, ativo: " eur / usd (otc) " } })).toEqual({ ok: true });
    expect((await enviar({ tipo: "otc_listar" })).registros).toMatchObject([{ ativo: "EUR/USD (OTC)" }]);
  });

  it("aceita payout copiado com o símbolo de porcentagem", async () => {
    const { enviar } = sessao();
    expect(await enviar({ ...marca, config: { ...config, payout: "85,5%" } })).toEqual({ ok: true });
    expect((await enviar({ tipo: "otc_listar" })).registros).toMatchObject([{ payout: 85.5 }]);
  });
});
