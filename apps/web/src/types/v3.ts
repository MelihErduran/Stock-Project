// SignalOS v3 portfolio API types — mirror apps/api/app/schemas.

export type V3PortfolioSummary = {
  id: string;
  name: string;
  timezone: string;
  weight_preset: string;
  email_digest_enabled: boolean;
  email_digest_hour: number;
  position_count: number;
  created_at: string;
  updated_at: string;
};

export type V3Position = {
  id: string;
  portfolio_id: string;
  symbol: string;
  shares: string;
  cost_basis_per_share: string;
  acquired_date: string | null;
  source?: "manual" | "robinhood" | string;
  created_at: string;
  updated_at: string;
};

export type BrokerConnection = {
  id: string;
  provider: string;
  broker_slug: string;
  account_name: string | null;
  portfolio_id: string | null;
  status: "pending" | "active" | "broken" | "disconnected" | string;
  last_synced_at: string | null;
  last_sync_error: string | null;
  position_count: number;
  created_at: string;
  updated_at: string;
};

export type BrokerLot = {
  id: string;
  symbol: string;
  trade_date: string;
  price: string;
  units: string;
  created_at: string;
};

export type V3AgentSource = {
  title: string;
  url?: string | null;
  published_at?: string | null;
};

export type V3FusionJson = {
  final_score?: number;
  signal_label?: string;
  confidence?: number;
  explanation?: string;
  positive_factors?: string[];
  negative_factors?: string[];
  [key: string]: unknown;
};

export type V3PositionEvaluation = {
  id: string;
  position_id: string;
  symbol: string;
  evaluated_at: string;
  status: "pending" | "running" | "done" | "failed";
  error: string | null;
  current_price: string | null;
  day_change_pct: string | null;
  unrealized_pnl_pct: string | null;
  bias_1d: string | null;
  confidence_1d: string | null;
  bias_5d: string | null;
  confidence_5d: string | null;
  bias_20d: string | null;
  confidence_20d: string | null;
  attention_score: number | null;
  bias_change_1d: string | null;
  bias_change_5d: string | null;
  bias_change_20d: string | null;
  driver_change: string | null;
  new_risk_flags: string[] | null;
  card_summary: string | null;
  what_to_watch: string[] | null;
  technical_json: Record<string, unknown> | null;
  news_json: {
    summary?: string;
    positive_factors?: string[];
    negative_factors?: string[];
    sources?: V3AgentSource[];
    [key: string]: unknown;
  } | null;
  macro_json: {
    regime_label?: string;
    summary?: string;
    upcoming_events?: Array<{ name?: string; date?: string; event_type?: string }>;
    [key: string]: unknown;
  } | null;
  fundamentals_json: {
    quality_label?: string;
    score?: number;
    earnings_date?: string | null;
    summary?: string;
    [key: string]: unknown;
  } | null;
  risk_json: {
    risk_flags?: string[];
    risk_factors?: string[];
    risk_note?: string;
    no_trade_flag?: boolean;
    [key: string]: unknown;
  } | null;
  fusion_1d_json: V3FusionJson | null;
  fusion_5d_json: V3FusionJson | null;
  fusion_20d_json: V3FusionJson | null;
};

export type V3PositionDetail = {
  position_id: string;
  portfolio_id: string;
  portfolio_name: string;
  symbol: string;
  shares: string;
  cost_basis_per_share: string;
  acquired_date: string | null;
  latest_evaluation: V3PositionEvaluation | null;
};

export type V3PositionHistoryPoint = {
  snapshot_id: string;
  snapshot_date: string;
  revision: number;
  evaluated_at: string;
  status: string;
  bias_1d: string | null;
  bias_5d: string | null;
  bias_20d: string | null;
  attention_score: number | null;
  current_price: string | null;
  day_change_pct: string | null;
  card_summary: string | null;
  bias_change_5d: string | null;
};

export type V3PositionHistory = {
  position_id: string;
  symbol: string;
  items: V3PositionHistoryPoint[];
};

export type V3PortfolioDetail = {
  id: string;
  name: string;
  timezone: string;
  weight_preset: string;
  email_digest_enabled: boolean;
  email_digest_hour: number;
  positions: V3Position[];
  created_at: string;
  updated_at: string;
};

export type V3BulkPositionsResponse = {
  accepted: V3Position[];
  rejected: Array<{ row: number; symbol: string | null; reason: string }>;
  warnings: string[];
};

export type V3MetricsPositionRow = {
  symbol: string;
  shares: number;
  price: number;
  value: number;
  weight_pct: number;
  day_pnl: number | null;
  day_change_pct: number | null;
  cost_basis: number;
  unrealized_pnl: number;
  sector: string;
  industry: string | null;
  macro_tag: string;
};

export type V3Metrics = {
  total_value: number;
  day_pnl: number | null;
  day_pnl_pct: number | null;
  total_unrealized_pnl: number;
  total_unrealized_pct: number | null;
  positions: V3MetricsPositionRow[];
  concentration: {
    top1_pct: number;
    top3_pct: number;
    top5_pct: number;
    herfindahl: number;
  };
  sector_exposure: Record<string, number>;
  sector_unknown_weight_pct: number;
  sector_footnote: string | null;
  macro_exposure: Record<string, number>;
  earnings_cluster: {
    count: number;
    weight_pct: number;
    symbols: string[];
    window_days: number;
  };
  flags: string[];
  as_of: string;
};

export type V3PortfolioAgent = {
  agent_name: string;
  headline: string;
  verdict: "steady" | "mixed" | "attention_needed";
  confidence: number;
  sections: {
    concentration_note: string;
    sector_note: string;
    macro_note: string;
    earnings_cluster_note: string;
    cross_position_themes: string[];
  };
  risk_flags: string[];
  compliance_note: string;
};

export type V3SnapshotSummary = {
  id: string;
  snapshot_date: string;
  revision: number;
  evaluated_at: string;
  status: "running" | "done" | "failed" | "partial" | "cancelled";
  phase: string;
  positions_total: number;
  positions_done: number;
  total_value: string | null;
  day_pnl: string | null;
  day_pnl_pct: string | null;
  error: string | null;
};

export type V3SnapshotDetail = {
  id: string;
  portfolio_id: string;
  snapshot_date: string;
  revision: number;
  evaluated_at: string;
  status: "running" | "done" | "failed" | "partial" | "cancelled";
  phase: string;
  positions_total: number;
  positions_done: number;
  total_value: string | null;
  day_pnl: string | null;
  day_pnl_pct: string | null;
  total_unrealized_pnl: string | null;
  total_unrealized_pct: string | null;
  metrics_json: V3Metrics | null;
  portfolio_agent_json: V3PortfolioAgent | null;
  effective_agent_mode: string | null;
  cache_hits: number;
  cache_misses: number;
  error: string | null;
  position_evaluations: V3PositionEvaluation[];
};

export type V3RefreshAccepted = {
  snapshot_id: string;
  job_id: string;
  status: string;
};

export type V3SnapshotStatus = {
  snapshot_id: string;
  status: "running" | "done" | "failed" | "partial" | "cancelled";
  phase: string;
  positions_total: number;
  positions_done: number;
  cache_hits: number;
  cache_misses: number;
  error: string | null;
  revision: number;
  snapshot_date: string;
};

export type V3DigestPreview = {
  subject: string;
  text_body: string;
  html_body: string;
  portfolio_id: string;
  snapshot_id: string;
  local_date: string;
  idempotency_key: string;
};

export type V3DigestFailure = {
  id: string;
  portfolio_id: string | null;
  subject: string;
  error_message: string | null;
  attempt_count: number;
  created_at: string;
};

export type V3Entitlements = {
  plan: string;
  max_portfolios: number;
  max_positions_per_portfolio: number;
  daily_manual_refreshes: number;
  email_digest_allowed: boolean;
  live_agents: boolean;
  priority_queue: boolean;
  weight_presets_allowed: boolean;
  pdf_export_allowed: boolean;
  week_over_week_allowed: boolean;
  refresh_used: number;
  refresh_limit: number;
  refresh_remaining: number;
  refresh_unlimited: boolean;
  quota_date: string;
};

export type V3WowCompare = {
  current_snapshot_id: string;
  prior_snapshot_id: string | null;
  current_date: string;
  prior_date: string | null;
  total_value_current: number | null;
  total_value_prior: number | null;
  total_value_delta: number | null;
  total_value_delta_pct: number | null;
  day_pnl_current: number | null;
  day_pnl_prior: number | null;
  verdict_current: string | null;
  verdict_prior: string | null;
  position_deltas: Array<{
    symbol: string;
    position_id: string | null;
    bias_5d_current: string | null;
    bias_5d_prior: string | null;
    bias_changed: boolean;
    attention_current: number | null;
    attention_prior: number | null;
  }>;
  summary: string;
};

export type V3DemoResponse = {
  portfolio: {
    id: string;
    name: string;
    timezone: string;
    position_count: number;
  };
  snapshot: V3SnapshotDetail;
};
