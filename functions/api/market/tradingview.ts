interface Statement {
  bind(...values: unknown[]): Statement;
  run(): Promise<unknown>;
  all(): Promise<{ results: Record<string, unknown>[] }>;
}
interface Env {
  MNEME_DB: { prepare(sql: string): Statement };
  TRADINGVIEW_WEBHOOK_SECRET?: string;
  MNEME_MARKET_READ_SECRET?: string;
}
interface Context { request: Request; env: Env }

const INTERVAL_MS = 5 * 60_000;
const MAX_BODY = 2_000;
const headers = { "cache-control": "no-store", "x-content-type-options": "nosniff" };
const json = (body: unknown, status = 200) => Response.json(body, { status, headers });

function equalSecret(actual: string, expected: string | undefined): boolean {
  if (!expected || actual.length !== expected.length) return false;
  let mismatch = 0;
  for (let i = 0; i < actual.length; i++) mismatch |= actual.charCodeAt(i) ^ expected.charCodeAt(i);
  return mismatch === 0;
}

function parseCandle(body: unknown, now: number) {
  if (!body || typeof body !== "object" || Array.isArray(body)) return null;
  const item = body as Record<string, unknown>;
  if (item.symbol !== "OANDA:XAUUSD" || item.timeframe !== "5" || !Number.isSafeInteger(item.time)) return null;
  const time = item.time as number;
  if (time < 0 || time % INTERVAL_MS !== 0 || time + INTERVAL_MS > now || time < now - 15 * 60_000) return null;
  const values = [item.open, item.high, item.low, item.close];
  if (!values.every((value) => typeof value === "number" && Number.isFinite(value) && value > 0)) return null;
  const [open, high, low, close] = values as [number, number, number, number];
  if (high < Math.max(open, close, low) || low > Math.min(open, close, high)) return null;
  return { time, open, high, low, close };
}

export function createTradingViewHandlers(now: () => number = Date.now) {
  const onRequestPost = async ({ request, env }: Context): Promise<Response> => {
    if (!env.TRADINGVIEW_WEBHOOK_SECRET) return json({ error: "Entrada do gráfico ainda não configurada." }, 503);
    const length = Number(request.headers.get("content-length") ?? 0);
    if (length > MAX_BODY) return json({ error: "Payload muito grande." }, 413);
    let body: Record<string, unknown>;
    try {
      const raw = await request.text();
      if (new TextEncoder().encode(raw).byteLength > MAX_BODY) return json({ error: "Payload muito grande." }, 413);
      body = JSON.parse(raw) as Record<string, unknown>;
    } catch { return json({ error: "Envie uma vela em JSON." }, 400); }
    if (!equalSecret(typeof body?.secret === "string" ? body.secret : "", env.TRADINGVIEW_WEBHOOK_SECRET)) return json({ error: "Credencial inválida." }, 401);
    const candle = parseCandle(body, now());
    if (!candle) return json({ error: "Esperava uma vela M5 fechada de OANDA:XAUUSD com OHLC válido." }, 422);
    try {
      await env.MNEME_DB.prepare(`INSERT OR IGNORE INTO tradingview_xauusd_m5 (opened_at, open, high, low, close, source, received_at)
        VALUES (?, ?, ?, ?, ?, 'OANDA:XAUUSD', ?)`)
        .bind(candle.time, candle.open, candle.high, candle.low, candle.close, new Date(now()).toISOString()).run();
      await env.MNEME_DB.prepare("DELETE FROM tradingview_xauusd_m5 WHERE received_at < ?")
        .bind(new Date(now() - 7 * 24 * 60 * 60_000).toISOString()).run();
      return json({ accepted: true }, 202);
    } catch { return json({ error: "Não foi possível guardar a vela." }, 503); }
  };

  const onRequestGet = async ({ request, env }: Context): Promise<Response> => {
    const token = request.headers.get("authorization")?.replace(/^Bearer\s+/i, "") ?? "";
    if (!equalSecret(token, env.MNEME_MARKET_READ_SECRET)) return json({ error: "Não autorizado." }, 401);
    const afterRaw = new URL(request.url).searchParams.get("after") ?? "0";
    const after = Number(afterRaw);
    if (!Number.isSafeInteger(after) || after < 0 || after > now()) return json({ error: "Cursor inválido." }, 400);
    try {
      const result = await env.MNEME_DB.prepare(`SELECT opened_at, open, high, low, close, source
        FROM tradingview_xauusd_m5 WHERE opened_at > ? ORDER BY opened_at ASC LIMIT 300`).bind(after).all();
      const candles = result.results.map((row) => ({
        time: Number(row.opened_at), open: Number(row.open), high: Number(row.high), low: Number(row.low),
        close: Number(row.close), source: row.source,
      }));
      return json({ symbol: "OANDA:XAUUSD", timeframe: "5", candles });
    } catch { return json({ error: "Não foi possível ler as velas." }, 503); }
  };
  return { onRequestPost, onRequestGet };
}

const handlers = createTradingViewHandlers();
export const onRequestPost = handlers.onRequestPost;
export const onRequestGet = handlers.onRequestGet;
