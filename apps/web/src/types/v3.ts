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
  created_at: string;
  updated_at: string;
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
  risk_json: { risk_flags?: string[]; risk_factors?: string[] } | null;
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
  status: "running" | "done" | "failed" | "partial";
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
  status: "running" | "done" | "failed" | "partial";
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
  status: "running" | "done" | "failed" | "partial";
  phase: string;
  positions_total: number;
  positions_done: number;
  cache_hits: number;
  cache_misses: number;
  error: string | null;
  revision: number;
  snapshot_date: string;
};
