"use client";

import { useState } from "react";

import {
  Badge,
  Button,
  Card,
  Eyebrow,
  Spinner,
  cn,
  type BadgeTone,
} from "@/components/ui";
import type {
  V3PortfolioAgent,
  V3SnapshotDetail,
  V3SnapshotSummary,
} from "@/types/v3";

import { BiasDistributionBar, SectorDonut, ValueSparkline } from "./charts";
import {
  flagLabel,
  formatMoney,
  formatPct,
  formatSignedMoney,
  humanizeBiasChange,
  humanizeFlagText,
  pnlColor,
} from "./format";

const VERDICT_TONES: Record<string, BadgeTone> = {
  steady: "bull",
  mixed: "warn",
  attention_needed: "bear",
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
    parts.push(
      `${biggestBias.symbol} 5d ${humanizeBiasChange(biggestBias.bias_change_5d)}`,
    );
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
    parts.push(
      `portfolio flags: ${newFlags.slice(0, 2).map(flagLabel).join(", ")}`,
    );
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
  /** Hides the refresh controls entirely (used by the read-only demo). */
  readOnly?: boolean;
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
  readOnly = false,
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
    .filter(
      (s) =>
        s.total_value !== null && (s.status === "done" || s.status === "partial"),
    )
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
    <Card as="section" padded={false} className="overflow-hidden">
      <div className="flex flex-wrap items-start justify-between gap-4 p-5 sm:p-6">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <Eyebrow>Total value</Eyebrow>
            <span className="font-mono text-[10px] text-subtle tnum">
              {snapshot.snapshot_date} · rev {snapshot.revision}
              {snapshot.status === "partial" ? " · partial" : ""}
            </span>
          </div>

          <p className="mt-1.5 font-mono text-[2.25rem] font-semibold leading-none tracking-[-0.03em] text-foreground tnum">
            {formatMoney(snapshot.total_value)}
          </p>

          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
            <span
              className={cn("font-mono tnum", pnlColor(snapshot.day_pnl))}
            >
              {formatSignedMoney(snapshot.day_pnl)} (
              {formatPct(snapshot.day_pnl_pct)}){" "}
              <span className="font-sans text-subtle">today</span>
            </span>
            <span
              className={cn(
                "font-mono tnum",
                pnlColor(snapshot.total_unrealized_pnl),
              )}
            >
              {formatSignedMoney(snapshot.total_unrealized_pnl)} (
              {formatPct(snapshot.total_unrealized_pct)}){" "}
              <span className="font-sans text-subtle">unrealized</span>
            </span>
          </div>

          <p className="mt-2 text-xs text-subtle">
            Evaluated{" "}
            {new Date(snapshot.evaluated_at).toLocaleString("en-US", {
              month: "short",
              day: "numeric",
              hour: "numeric",
              minute: "2-digit",
            })}
          </p>
        </div>

        {readOnly ? null : (
          <div className="flex flex-col items-end gap-1.5">
            <div className="flex items-center gap-2">
              {refreshing ? (
                <Button
                  type="button"
                  variant="outline"
                  onClick={onStop}
                  disabled={stopping || !onStop}
                >
                  {stopping ? "Stopping…" : "Stop"}
                </Button>
              ) : null}
              <Button
                type="button"
                onClick={onRefresh}
                disabled={refreshDisabled}
              >
                {refreshing ? <Spinner /> : null}
                {refreshing ? "Evaluating…" : "Refresh"}
              </Button>
            </div>
            {refreshUnlimited ? (
              <p className="text-xs text-subtle">Unlimited refreshes</p>
            ) : refreshRemaining !== null &&
              refreshRemaining !== undefined &&
              refreshLimit !== null &&
              refreshLimit !== undefined ? (
              <p className="font-mono text-xs text-subtle tnum">
                {refreshRemaining}/{refreshLimit} refreshes left today
              </p>
            ) : null}
            {exhausted ? (
              <p className="max-w-60 text-right text-xs leading-5 text-warn">
                Daily refresh limit reached. Nightly evaluation still runs;
                upgrade for more on-demand refreshes.
              </p>
            ) : null}
            {refreshError ? (
              <p className="max-w-60 text-right text-xs leading-5 text-bear">
                {refreshError}
              </p>
            ) : null}
          </div>
        )}
      </div>

      {agent ? (
        <div className="flex flex-wrap items-center gap-3 border-t border-line bg-surface-2/60 px-5 py-3.5 sm:px-6">
          <Badge
            tone={VERDICT_TONES[agent.verdict] ?? "warn"}
            className="capitalize"
          >
            {agent.verdict.replace(/_/g, " ")}
          </Badge>
          <p className="min-w-0 flex-1 text-sm leading-6 text-foreground">
            {humanizeFlagText(agent.headline)}
          </p>
        </div>
      ) : null}

      {flags.length > 0 ? (
        <div className="border-t border-line px-5 py-4 sm:px-6">
          <div className="flex flex-wrap gap-2">
            {flags.map((flag) => (
              <button
                key={flag}
                type="button"
                onClick={() => setOpenFlag(openFlag === flag ? null : flag)}
                aria-expanded={openFlag === flag}
                className={cn(
                  "rounded-full border px-2.5 py-0.5 text-[11px] font-medium leading-5 transition-colors",
                  openFlag === flag
                    ? "border-warn bg-warn text-white"
                    : "border-warn-line bg-warn-soft text-warn hover:border-warn",
                )}
              >
                {flagLabel(flag)}
              </button>
            ))}
          </div>
          {openFlag ? (
            <p className="mt-3 animate-fade-in rounded-xl border border-warn-line bg-warn-soft px-3.5 py-2.5 text-xs leading-5 text-warn">
              {flagNote(agent, openFlag)
                ? humanizeFlagText(flagNote(agent, openFlag)!)
                : "No portfolio agent note for this flag."}
            </p>
          ) : null}
        </div>
      ) : null}

      {changed ? (
        <div className="border-t border-line px-5 py-4 sm:px-6">
          <p className="border-l-2 border-brand pl-3 text-sm leading-6 text-muted">
            <span className="font-medium text-foreground">Since yesterday:</span>{" "}
            {changed}
          </p>
        </div>
      ) : null}

      <div className="grid gap-6 border-t border-line bg-surface-2/40 p-5 sm:p-6 md:grid-cols-3">
        <div>
          <Eyebrow className="mb-2">Value · 30 days</Eyebrow>
          <ValueSparkline points={valuePoints} />
        </div>
        <div>
          <Eyebrow className="mb-2">Sector exposure</Eyebrow>
          <SectorDonut
            exposure={metrics?.sector_exposure ?? {}}
            unknownPct={metrics?.sector_unknown_weight_pct ?? 0}
          />
          {metrics?.sector_footnote ? (
            <p className="mt-2 text-[10px] leading-4 text-subtle">
              {metrics.sector_footnote}
            </p>
          ) : null}
        </div>
        <div>
          <Eyebrow className="mb-2">5d bias distribution</Eyebrow>
          <BiasDistributionBar
            bullish={bull}
            neutral={neut}
            bearish={bear}
            other={other}
          />
        </div>
      </div>
    </Card>
  );
}
