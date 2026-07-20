export type HealthResponse = {
  status: string;
};

export type User = {
  id: string;
  email: string;
  name: string;
  role: string;
  plan: string;
  onboarding_completed: boolean;
  created_at: string;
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

export type FeedbackItem = {
  id: string;
  author_name: string;
  content: string;
  created_at: string;
};

export type AgentRunsByDay = {
  date: string;
  count: number;
};

export type Evidence = {
  agent_runs_total: number;
  agent_runs_today: number;
  agent_outputs_total: number;
  signals_generated_total: number;
  signals_generated_today: number;
  alerts_sent_total: number;
  alerts_sent_today: number;
  risk_blocks_triggered: number;
  news_articles_analyzed: number;
  active_users: number;
  revenue_total: string;
  feedback_count: number;
  feedback_recent: FeedbackItem[];
  agent_runs_by_day: AgentRunsByDay[];
  v3_active_portfolios?: number;
  v3_total_positions?: number;
  v3_snapshots_today?: number;
  v3_cache_hits_today?: number;
  v3_cache_misses_today?: number;
  v3_digest_sent_today?: number;
  v3_digest_failed_today?: number;
  v3_position_eval_failures_today?: number;
  v3_last_successful_snapshot_at?: string | null;
};

export type EvidenceSettingsResponse = {
  active_users: number;
  revenue_total: string;
  updated_at: string;
};
