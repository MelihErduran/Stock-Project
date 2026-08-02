import type { BadgeTone } from "@/components/ui";

export function formatMoney(value: number | string | null | undefined): string {
  if (value === null || value === undefined) return "—";
  const num = typeof value === "string" ? Number(value) : value;
  if (!Number.isFinite(num)) return "—";
  return num.toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 2,
  });
}

/** Compact money for dense chips and axis labels ($1.2K, $3.4M). */
export function formatCompactMoney(
  value: number | string | null | undefined,
): string {
  if (value === null || value === undefined) return "—";
  const num = typeof value === "string" ? Number(value) : value;
  if (!Number.isFinite(num)) return "—";
  return num.toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
    notation: "compact",
    maximumFractionDigits: 1,
  });
}

export function formatSignedMoney(
  value: number | string | null | undefined,
): string {
  if (value === null || value === undefined) return "—";
  const num = typeof value === "string" ? Number(value) : value;
  if (!Number.isFinite(num)) return "—";
  const sign = num > 0 ? "+" : "";
  return `${sign}${formatMoney(num)}`;
}

export function formatPct(
  value: number | string | null | undefined,
  digits = 2,
): string {
  if (value === null || value === undefined) return "—";
  const num = typeof value === "string" ? Number(value) : value;
  if (!Number.isFinite(num)) return "—";
  const sign = num > 0 ? "+" : "";
  return `${sign}${num.toFixed(digits)}%`;
}

export function pnlColor(value: number | string | null | undefined): string {
  if (value === null || value === undefined) return "text-subtle";
  const num = typeof value === "string" ? Number(value) : value;
  if (!Number.isFinite(num) || num === 0) return "text-subtle";
  return num > 0 ? "text-bull" : "text-bear";
}

/**
 * Inline class string for a bias chip, keyed by the v3 bias enum. The
 * `cautious_*` / `high_risk_no_trade` keys are the legacy v1 fusion labels —
 * they still reach the UI through the seeded demo payload.
 */
export const BIAS_STYLES: Record<string, string> = {
  strong_bullish: "border border-transparent bg-bull text-white",
  bullish: "border border-bull-line bg-bull-soft text-bull",
  cautious_bullish: "border border-bull-line bg-bull-soft text-bull",
  lean_bullish: "border border-bull-line/60 bg-transparent text-bull",
  neutral: "border border-line bg-surface-2 text-muted",
  lean_bearish: "border border-bear-line/60 bg-transparent text-bear",
  bearish: "border border-bear-line bg-bear-soft text-bear",
  cautious_bearish: "border border-bear-line bg-bear-soft text-bear",
  strong_bearish: "border border-transparent bg-bear text-white",
  high_risk_watch: "border border-warn-line bg-warn-soft text-warn",
  high_risk_no_trade: "border border-warn-line bg-warn-soft text-warn",
};

const BIAS_TONES: Record<string, BadgeTone> = {
  strong_bullish: "solid-bull",
  bullish: "bull",
  cautious_bullish: "bull",
  lean_bullish: "bull",
  neutral: "neutral",
  lean_bearish: "bear",
  bearish: "bear",
  cautious_bearish: "bear",
  strong_bearish: "solid-bear",
  high_risk_watch: "warn",
  high_risk_no_trade: "warn",
};

export function formatFusionScore(
  score: number | null | undefined,
): string | null {
  if (score === null || score === undefined || !Number.isFinite(score))
    return null;
  const rounded = Math.round(score);
  return rounded > 0 ? `+${rounded}` : `${rounded}`;
}

export function biasLabel(bias: string | null): string {
  if (!bias) return "—";
  return bias.replace(/_/g, " ");
}

export function biasStyle(bias: string | null): string {
  if (!bias) return BIAS_STYLES.neutral;
  return BIAS_STYLES[bias] ?? BIAS_STYLES.neutral;
}

export function biasTone(bias: string | null): BadgeTone {
  if (!bias) return "neutral";
  return BIAS_TONES[bias] ?? "neutral";
}

/** Direction of a bias, used to color confidence bars and sparkline strokes. */
export function biasDirection(
  bias: string | null,
): "bull" | "bear" | "flat" | "warn" {
  if (!bias) return "flat";
  if (bias.startsWith("high_risk")) return "warn";
  if (bias.includes("bullish")) return "bull";
  if (bias.includes("bearish")) return "bear";
  return "flat";
}

const FLAG_LABELS: Record<string, string> = {
  concentration_top1: "Top-1 concentration",
  concentration_top3: "Top-3 concentration",
  earnings_cluster: "Earnings cluster",
  macro_fed_sensitive: "Fed-sensitive exposure",
  macro_fed_sensitive_event_risk: "Fed-sensitive event risk",
  correlation_mega_cap_tech: "Mega-cap tech correlation",
  correlation_energy: "Energy correlation",
};

/** Display label for portfolio / risk flag IDs (e.g. concentration_top1). */
export function flagLabel(flag: string): string {
  const key = flag.trim();
  if (!key) return "";
  if (FLAG_LABELS[key]) return FLAG_LABELS[key];
  if (key.startsWith("sector_")) {
    return `${key.slice("sector_".length).replace(/_/g, " ")} sector`;
  }
  if (key.startsWith("macro_")) {
    return key.slice("macro_".length).replace(/_/g, " ");
  }
  if (key.startsWith("correlation_")) {
    return `${key.slice("correlation_".length).replace(/_/g, " ")} correlation`;
  }
  if (key.startsWith("concentration_")) {
    return `Concentration (${key.slice("concentration_".length).replace(/_/g, " ")})`;
  }
  return key.replace(/_/g, " ");
}

const FLAG_TOKEN_RE =
  /concentration_top1|concentration_top3|earnings_cluster|macro_fed_sensitive_event_risk|macro_fed_sensitive|correlation_mega_cap_tech|correlation_energy|sector_[A-Za-z0-9_]+|macro_[A-Za-z0-9_]+|correlation_[A-Za-z0-9_]+|concentration_[A-Za-z0-9_]+/g;

/** Replace raw flag IDs embedded in agent prose with readable labels. */
export function humanizeFlagText(text: string): string {
  return text.replace(FLAG_TOKEN_RE, (token) => flagLabel(token));
}

/** Turn `lean_bullish → high_risk_watch` into readable bias copy. */
export function humanizeBiasChange(change: string | null | undefined): string {
  if (!change) return "";
  return change
    .split(/(→|->)/)
    .map((part) => {
      const trimmed = part.trim();
      if (!trimmed) return "";
      if (trimmed === "→" || trimmed === "->") return "→";
      return biasLabel(trimmed);
    })
    .filter(Boolean)
    .join(" ");
}
