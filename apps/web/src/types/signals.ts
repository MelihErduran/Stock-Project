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

export type AgentSource = {
  title: string;
  url: string | null;
  published_at?: string | null;
};

export type AgentOutputView = {
  agent_name: string;
  score: number;
  confidence: number;
  summary: string;
  risks: string[];
  sources: AgentSource[];
  raw_json: Record<string, unknown>;
};

export type SignalDetail = {
  id: string;
  symbol: string;
  signal_type: "buy" | "sell" | "hold" | "watch";
  title: string;
  summary: string;
  confidence: number;
  final_score: number;
  signal_label: string;
  risk_level: string;
  invalidation_condition: string;
  recommended_mode: string;
  source: string;
  created_at: string;
};

export type SignalDetailResponse = {
  signal: SignalDetail;
  agent_outputs: AgentOutputView[];
  derived_entry_price: string | null;
  paper_trade_status: "none" | "open" | "closed";
  paper_trade: PaperTrade | null;
};

export type PaperTrade = {
  id: string;
  signal_run_id: string;
  symbol: string;
  direction: "long" | "short";
  entry_price: string;
  entry_time: string;
  exit_price: string | null;
  exit_time: string | null;
  status: "open" | "closed";
  pnl_percent: string | null;
  created_at: string;
  pricing_model: string;
  estimated_exit_price: string | null;
};

export type PaperTradesResponse = {
  items: PaperTrade[];
};

export type Alert = {
  id: string;
  signal_run_id: string | null;
  symbol: string | null;
  channel: string;
  recipient: string;
  subject: string;
  status: "pending" | "sent" | "failed" | "skipped";
  error_message: string | null;
  sent_at: string | null;
  created_at: string;
};

export type AlertsResponse = {
  items: Alert[];
};
