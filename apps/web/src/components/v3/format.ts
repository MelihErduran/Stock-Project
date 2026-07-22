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
  if (value === null || value === undefined) return "text-zinc-500";
  const num = typeof value === "string" ? Number(value) : value;
  if (!Number.isFinite(num) || num === 0) return "text-zinc-500";
  return num > 0 ? "text-emerald-600" : "text-red-500";
}

export const BIAS_STYLES: Record<string, string> = {
  strong_bullish: "bg-emerald-600 text-white",
  bullish: "bg-emerald-100 text-emerald-800 dark:bg-emerald-900 dark:text-emerald-200",
  lean_bullish:
    "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300",
  neutral: "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300",
  lean_bearish: "bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-300",
  bearish: "bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200",
  strong_bearish: "bg-red-600 text-white",
  high_risk_watch: "bg-amber-100 text-amber-800 dark:bg-amber-900 dark:text-amber-200",
};

export function formatFusionScore(score: number | null | undefined): string | null {
  if (score === null || score === undefined || !Number.isFinite(score)) return null;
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

export function flagLabel(flag: string): string {
  return flag.replace(/_/g, " ");
}
