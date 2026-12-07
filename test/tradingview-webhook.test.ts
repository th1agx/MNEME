import { describe, expect, it, vi } from "vitest";
import { createTradingViewHandlers } from "../functions/api/market/tradingview.js";

const now = Date.UTC(2026, 10, 24, 15, 5);
const candle = { secret: "write-key", symbol: "OANDA:XAUUSD", timeframe: "5", time: now - 300_000, open: 2650, high: 2652, low: 2649, close: 2651 };

function db() {
  const run = vi.fn(async () => ({ success: true }));
  const all = vi.fn(async () => ({ results: [{ opened_at: candle.time, open: 2650, high: 2652, low: 2649, close: 2651, source: "OANDA:XAUUSD" }] }));
  const prepare = vi.fn((_sql: string) => {
    const statement = { bind: vi.fn(() => statement), run, all };
    return statement;
  });
  return { env: { MNEME_DB: { prepare }, TRADINGVIEW_WEBHOOK_SECRET: "write-key", MNEME_MARKET_READ_SECRET: "read-key" }, prepare, run, all };
}

describe("entrada das velas M5 do TradingView", () => {
  it("grava somente uma vela fechada de OANDA XAUUSD com credencial válida", async () => {
    const state = db();
    const { onRequestPost } = createTradingViewHandlers(() => now);
    const response = await onRequestPost({ request: new Request("https://mneme.example/api/market/tradingview", { method: "POST", body: JSON.stringify(candle) }), env: state.env });
    expect(response.status).toBe(202);
    expect(state.run).toHaveBeenCalledTimes(2); // inserção idempotente e retenção de sete dias
    expect(state.prepare.mock.calls[0]?.[0]).toContain("INSERT");
  });

  it.each([
    { ...candle, secret: "wrong" },
    { ...candle, symbol: "BINANCE:XAUUSDT" },
    { ...candle, timeframe: "15" },
    { ...candle, time: now },
    { ...candle, high: 2649 },
  ])("recusa payload sem autenticação ou com ativo, período, fechamento ou OHLC inválido", async (body) => {
    const state = db();
    const { onRequestPost } = createTradingViewHandlers(() => now);
    const response = await onRequestPost({ request: new Request("https://mneme.example/api/market/tradingview", { method: "POST", body: JSON.stringify(body) }), env: state.env });
    expect(response.status).toBeGreaterThanOrEqual(400);
    expect(state.run).not.toHaveBeenCalled();
  });

  it("devolve velas ao coletor Python apenas com credencial de leitura", async () => {
    const state = db();
    const { onRequestGet } = createTradingViewHandlers(() => now);
    const request = new Request(`https://mneme.example/api/market/tradingview?after=${now - 600_000}`, { headers: { authorization: "Bearer read-key" } });
    const response = await onRequestGet({ request, env: state.env });
    expect(response.status).toBe(200);
    expect(state.all).toHaveBeenCalledOnce();
    expect(await response.json()).toMatchObject({ symbol: "OANDA:XAUUSD", timeframe: "5", candles: [{ time: candle.time, open: 2650, close: 2651 }] });
  });

  it("não permite leitura pública nem reusa a credencial de escrita", async () => {
    const state = db();
    const { onRequestGet } = createTradingViewHandlers(() => now);
    const response = await onRequestGet({ request: new Request("https://mneme.example/api/market/tradingview", { headers: { authorization: "Bearer write-key" } }), env: state.env });
    expect(response.status).toBe(401);
    expect(state.all).not.toHaveBeenCalled();
  });
});
