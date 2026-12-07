-- Velas nativas de 5 minutos recebidas do gráfico OANDA XAUUSD no TradingView.
CREATE TABLE IF NOT EXISTS tradingview_xauusd_m5 (
  opened_at INTEGER PRIMARY KEY,
  open REAL NOT NULL CHECK (open > 0),
  high REAL NOT NULL CHECK (high >= open AND high >= close AND high >= low),
  low REAL NOT NULL CHECK (low > 0 AND low <= open AND low <= close),
  close REAL NOT NULL CHECK (close > 0),
  source TEXT NOT NULL CHECK (source = 'OANDA:XAUUSD'),
  received_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_tradingview_xauusd_m5_received
  ON tradingview_xauusd_m5(received_at);
