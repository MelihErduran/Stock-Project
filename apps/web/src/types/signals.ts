export type HealthResponse = {
  status: string;
};

export type WatchlistItem = {
  id: string;
  symbol: string;
  company_name: string;
  price_change_pct: string;
  sort_order: number;
  created_at: string;
};

export type Signal = {
  id: string;
  symbol: string;
  signal_type: "buy" | "sell" | "hold" | "watch";
  title: string;
  summary: string;
  confidence: number;
  source: string;
  created_at: string;
};

export type WatchlistResponse = {
  items: WatchlistItem[];
};

export type SignalsResponse = {
  items: Signal[];
};

export type TechnicalSignal = {
  id: string;
  symbol: string;
  source: string;
  timeframe: string;
  signal: string;
  technical_score: number;
  trend_score: number;
  momentum_score: number;
  volume_score: number;
  relative_volume: string;
  atr: string | null;
  bar_time: string;
  received_at: string;
};

export type TechnicalSignalsResponse = {
  items: TechnicalSignal[];
};
