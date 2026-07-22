"use client";

import { useState } from "react";

import type {
  V3PortfolioAgent,
  V3SnapshotDetail,
  V3SnapshotSummary,
} from "@/types/v3";

import {
  BiasDistributionBar,
  SectorDonut,
  ValueSparkline,
} from "./charts";
import { ComplianceDisclaimer } from "./ComplianceDisclaimer";
import {
  flagLabel,
  formatPct,
  formatMoney,
  formatSignedMoney,
  pnlColor,
} from "./format";

const VERDICT_STYLES: Record<string, string> = {
  steady:
    "bg-emerald-100 text-emerald-800 dark:bg-emerald-900 dark:text-emerald-200",
  mixed: "bg-amber-100 text-amber-800 dark:bg-amber-900 dark:text-amber-200",
  attention_needed:
    "bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200",
};

function flagNote(agent: V3PortfolioAgent | null, flag: string): string | null {
  if (!agent) return null;
  if (flag.startsWith("concentration")) return agent.sections.concentration_note;
  if (flag.startsWith("sector") || flag.startsWith("correlation"))
    return agent.sections.sector_note;
  if (flag.startsWith("macro")) return agent.sections.macro_note;
  if (flag.startsWith("earnings")) return agent.sections.earnings_cluster_note;
  return null;
}

function whatChangedLine(snapshot: V3SnapshotDetail): string | null {
  const done = snapshot.position_evaluations.filter((e) => e.status === "done");
  if (done.length === 0) return null;

  const parts: string[] = [];

  const biggestBias = done
    .filter((e) => e.bias_change_5d)
    .sort((a, b) => (b.attention_score ?? 0) - (a.attention_score ?? 0))[0];
  if (biggestBias) {
    parts.push(`${biggestBias.symbol} 5d ${biggestBias.bias_change_5d}`);
  }

  const biggestMove = [...done].sort(
    (a, b) =>
      Math.abs(Number(b.day_change_pct ?? 0)) -
      Math.abs(Number(a.day_change_pct ?? 0)),
  )[0];
  if (biggestMove && biggestMove.day_change_pct !== null) {
    parts.push(
      `${biggestMove.symbol} ${formatPct(biggestMove.day_change_pct)} today`,
    );
  }

  const newFlags = snapshot.metrics_json?.flags ?? [];
  if (newFlags.length > 0) {
    parts.push(`portfolio flags: ${newFlags.slice(0, 2).map(flagLabel).join(", ")}`);
  }

  return parts.length > 0 ? parts.join(" · ") : null;
}

type Props = {
  snapshot: V3SnapshotDetail;
  history: V3SnapshotSummary[];
  onRefresh: () => void;
  onStop?: () => void;
  refreshing: boolean;
  stopping?: boolean;
  refreshError: string | null;
  refreshRemaining?: number | null;
  refreshLimit?: number | null;
  refreshUnlimited?: boolean;
};

export function PortfolioSummaryCard({
  snapshot,
  history,
  onRefresh,
  onStop,
  refreshing,
  stopping = false,
  refreshError,
  refreshRemaining,
  refreshLimit,
  refreshUnlimited = false,
}: Props) {
  const [openFlag, setOpenFlag] = useState<string | null>(null);

  const metrics = snapshot.metrics_json;
  const agent = snapshot.portfolio_agent_json;
  const flags = metrics?.flags ?? [];
  const exhausted =
    !refreshUnlimited &&
    refreshRemaining !== null &&
    refreshRemaining !== undefined &&
    refreshRemaining === 0;
  const refreshDisabled = refreshing || exhausted;

  const valuePoints = history
    .filter((s) => s.total_value !== null && (s.status === "done" || s.status === "partial"))
    .map((s) => ({ date: s.snapshot_date, value: Number(s.total_value) }))
    .reverse();

  const done = snapshot.position_evaluations.filter((e) => e.status === "done");
  const bull = done.filter(
    (e) =>
      e.bias_5d === "bullish" ||
      e.bias_5d === "strong_bullish" ||
      e.bias_5d === "lean_bullish",
  ).length;
  const bear = done.filter(
    (e) =>
      e.bias_5d === "bearish" ||
      e.bias_5d === "strong_bearish" ||
      e.bias_5d === "lean_bearish",
  ).length;
  const neut = done.filter((e) => e.bias_5d === "neutral").length;
  const other = done.length - bull - bear - neut;

  const changed = whatChangedLine(snapshot);

  return (
    <section className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-950">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs text-zinc-500">
            Evaluated{" "}
            {new Date(snapshot.evaluated_at).toLocaleString("en-US", {
              month: "short",
              day: "numeric",
              hour: "numeric",
              minute: "2-digit",
            })}
            {" · "}
            {snapshot.snapshot_date} rev {snapshot.revision}
            {snapshot.status === "partial" ? " · partial" : ""}
          </p>
          <div className="mt-1 flex flex-wrap items-baseline gap-x-4 gap-y-1">
            <span className="text-3xl font-semibold text-zinc-950 dark:text-zinc-50">
              {formatMoney(snapshot.total_value)}
            </span>
            <span className={`text-sm font-medium ${pnlColor(snapshot.day_pnl)}`}>
              {formatSignedMoney(snapshot.day_pnl)} (
              {formatPct(snapshot.day_pnl_pct)}) today
            </span>
            <span
              className={`text-sm ${pnlColor(snapshot.total_unrealized_pnl)}`}
            >
              {formatSignedMoney(snapshot.total_unrealized_pnl)} (
              {formatPct(snapshot.total_unrealized_pct)}) unrealized
            </span>
          </div>
        </div>
        <div className="flex flex-col items-end gap-1">
          <div className="flex items-center gap-2">
            {refreshing ? (
              <button
                type="button"
                onClick={onStop}
                disabled={stopping || !onStop}
                className="rounded-lg border border-zinc-300 bg-white px-4 py-2 text-sm font-medium text-zinc-800 transition hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100 dark:hover:bg-zinc-800"
              >
                {stopping ? "Stopping…" : "Stop"}
              </button>
            ) : null}
            <button
              type="button"
              onClick={onRefresh}
              disabled={refreshDisabled}
              className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-zinc-700 disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-zinc-300"
            >
              {refreshing ? "Evaluating…" : "Refresh"}
            </button>
          </div>
          {refreshUnlimited ? (
            <p className="text-xs text-zinc-500">Unlimited refreshes</p>
          ) : refreshRemaining !== null &&
            refreshRemaining !== undefined &&
            refreshLimit !== null &&
            refreshLimit !== undefined ? (
            <p className="text-xs text-zinc-500">
              {refreshRemaining} of {refreshLimit} refreshes left today
            </p>
          ) : null}
          {exhausted ? (
            <p className="max-w-60 text-right text-xs text-amber-700 dark:text-amber-300">
              Daily refresh limit reached. Nightly evaluation still runs; upgrade
              for more on-demand refreshes.
            </p>
          ) : null}
          {refreshError ? (
            <p className="max-w-60 text-right text-xs text-red-500">
              {refreshError}
            </p>
          ) : null}
        </div>
      </div>

      {agent ? (
        <div className="mt-5 flex flex-wrap items-center gap-3">
          <span
            className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
              VERDICT_STYLES[agent.verdict] ?? VERDICT_STYLES.mixed
            }`}
          >
            {agent.verdict.replace(/_/g, " ")}
          </span>
          <p className="text-sm text-zinc-700 dark:text-zinc-300">
            {agent.headline}
          </p>
        </div>
      ) : null}

      {flags.length > 0 ? (
        <div className="mt-4">
          <div className="flex flex-wrap gap-2">
            {flags.map((flag) => (
              <button
                key={flag}
                type="button"
                onClick={() => setOpenFlag(openFlag === flag ? null : flag)}
                className={`rounded-full border px-2.5 py-0.5 text-xs font-medium transition ${
                  openFlag === flag
                    ? "border-amber-400 bg-amber-100 text-amber-900 dark:bg-amber-900 dark:text-amber-100"
                    : "border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-300"
                }`}
              >
                {flagLabel(flag)}
              </button>
            ))}
          </div>
          {openFlag ? (
            <p className="mt-2 rounded-lg bg-amber-50 px-3 py-2 text-xs leading-5 text-amber-900 dark:bg-amber-950 dark:text-amber-200">
              {flagNote(agent, openFlag) ??
                "No portfolio agent note for this flag."}
            </p>
          ) : null}
        </div>
      ) : null}

      {changed ? (
        <p className="mt-4 border-l-2 border-zinc-300 pl-3 text-sm text-zinc-600 dark:border-zinc-700 dark:text-zinc-400">
          <span className="font-medium text-zinc-900 dark:text-zinc-100">
            Since yesterday:
          </span>{" "}
          {changed}
        </p>
      ) : null}

      <div className="mt-6 grid gap-6 border-t border-zinc-100 pt-5 sm:grid-cols-3 dark:border-zinc-900">
        <div>
          <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
            Value · 30 days
          </p>
          <ValueSparkline points={valuePoints} />
        </div>
        <div>
          <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
            Sector exposure
          </p>
          <SectorDonut
            exposure={metrics?.sector_exposure ?? {}}
            unknownPct={metrics?.sector_unknown_weight_pct ?? 0}
          />
          {metrics?.sector_footnote ? (
            <p className="mt-1.5 text-[10px] leading-4 text-zinc-400">
              {metrics.sector_footnote}
            </p>
          ) : null}
        </div>
        <div>
          <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
            Bias distribution
          </p>
          <BiasDistributionBar
            bullish={bull}
            neutral={neut}
            bearish={bear}
            other={other}
          />
        </div>
      </div>

      <ComplianceDisclaimer className="mt-5 border-t border-zinc-100 pt-3 text-left text-[11px] leading-4 text-zinc-400 dark:border-zinc-900" />
    </section>
  );
}
