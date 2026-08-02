"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import {
  Alert,
  Badge,
  Card,
  Eyebrow,
  EmptyState,
  Skeleton,
  cn,
} from "@/components/ui";
import { fetchV3Snapshot, fetchV3Snapshots, fetchV3WeekOverWeek } from "@/lib/api";
import type { V3SnapshotDetail, V3SnapshotSummary, V3WowCompare } from "@/types/v3";

import {
  biasLabel,
  biasStyle,
  flagLabel,
  formatMoney,
  formatPct,
  formatSignedMoney,
  humanizeFlagText,
  pnlColor,
} from "./format";

type Props = { portfolioId: string };

export function PortfolioHistoryView({ portfolioId }: Props) {
  const [summaries, setSummaries] = useState<V3SnapshotSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<V3SnapshotDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [wow, setWow] = useState<V3WowCompare | null>(null);
  const [wowError, setWowError] = useState<string | null>(null);

  // Latest revision per date
  const byDate = useMemo(() => {
    const map = new Map<string, V3SnapshotSummary>();
    for (const snap of summaries) {
      const existing = map.get(snap.snapshot_date);
      if (!existing || snap.revision > existing.revision) {
        map.set(snap.snapshot_date, snap);
      }
    }
    return Array.from(map.values()).sort((a, b) =>
      b.snapshot_date.localeCompare(a.snapshot_date),
    );
  }, [summaries]);

  useEffect(() => {
    let cancelled = false;
    const timer = setTimeout(async () => {
      try {
        const rows = await fetchV3Snapshots(portfolioId, 60);
        if (!cancelled) {
          setSummaries(rows);
          const first = rows[0];
          if (first) setSelectedId(first.id);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load history");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
      try {
        const compare = await fetchV3WeekOverWeek(portfolioId);
        if (!cancelled) {
          setWow(compare);
          setWowError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setWow(null);
          const message =
            err instanceof Error ? err.message : "Week-over-week unavailable";
          // Soft-fail for Free/Personal (403) — only show for unexpected errors.
          if (!message.includes("403") && !message.includes("Investor")) {
            setWowError(message);
          }
        }
      }
    }, 0);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [portfolioId]);

  useEffect(() => {
    if (!selectedId) return;
    let cancelled = false;
    const timer = setTimeout(async () => {
      setDetailLoading(true);
      try {
        const snap = await fetchV3Snapshot(portfolioId, selectedId);
        if (!cancelled) setDetail(snap);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load snapshot");
        }
      } finally {
        if (!cancelled) setDetailLoading(false);
      }
    }, 0);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [portfolioId, selectedId]);

  if (loading) {
    return (
      <div className="space-y-5">
        <Skeleton className="h-16 w-64 rounded-xl" />
        <div className="grid gap-6 lg:grid-cols-[240px_1fr]">
          <Skeleton className="h-64 rounded-2xl" />
          <Skeleton className="h-96 rounded-2xl" />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <Link
          href="/v3/dashboard"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-muted transition-colors hover:text-foreground"
        >
          <span aria-hidden="true">←</span> Dashboard
        </Link>
        <h2 className="mt-3 text-xl font-semibold tracking-tight text-foreground">
          Snapshot history
        </h2>
        <p className="mt-1 text-sm text-muted">
          Latest revision per date · read-only inspection
        </p>
      </div>

      {wow ? (
        <Card as="section">
          <Eyebrow>Week-over-week</Eyebrow>
          <p className="mt-2 text-sm leading-6 text-foreground">{wow.summary}</p>
          {wow.prior_date ? (
            <p className="mt-1.5 font-mono text-xs text-subtle tnum">
              {wow.current_date} vs {wow.prior_date}
              {wow.verdict_current || wow.verdict_prior
                ? ` · verdict ${wow.verdict_prior ?? "—"} → ${wow.verdict_current ?? "—"}`
                : ""}
            </p>
          ) : null}
          {wow.position_deltas.filter((d) => d.bias_changed).length > 0 ? (
            <ul className="mt-4 space-y-1.5 border-t border-line pt-3.5">
              {wow.position_deltas
                .filter((d) => d.bias_changed)
                .slice(0, 8)
                .map((d) => (
                  <li
                    key={d.symbol}
                    className="flex flex-wrap items-center gap-2 text-sm"
                  >
                    <span className="font-mono font-medium text-foreground">
                      {d.symbol}
                    </span>
                    <span
                      className={cn(
                        "rounded px-1.5 py-0.5 text-[11px] capitalize",
                        biasStyle(d.bias_5d_prior),
                      )}
                    >
                      {biasLabel(d.bias_5d_prior)}
                    </span>
                    <span aria-hidden="true" className="text-subtle">
                      →
                    </span>
                    <span
                      className={cn(
                        "rounded px-1.5 py-0.5 text-[11px] capitalize",
                        biasStyle(d.bias_5d_current),
                      )}
                    >
                      {biasLabel(d.bias_5d_current)}
                    </span>
                  </li>
                ))}
            </ul>
          ) : null}
        </Card>
      ) : null}

      {wowError ? <p className="text-xs text-subtle">{wowError}</p> : null}

      {error ? <Alert tone="error">{error}</Alert> : null}

      {byDate.length === 0 ? (
        <EmptyState
          title="No snapshots yet"
          description="Evaluate the portfolio from the dashboard to start building history."
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-[240px_1fr]">
          <aside className="lg:sticky lg:top-32 lg:self-start">
            <Eyebrow className="mb-2 px-1">
              {byDate.length} snapshot{byDate.length === 1 ? "" : "s"}
            </Eyebrow>
            <div className="max-h-[70vh] space-y-1 overflow-y-auto pr-1">
              {byDate.map((snap) => {
                const active = selectedId === snap.id;
                return (
                  <button
                    key={snap.id}
                    type="button"
                    onClick={() => setSelectedId(snap.id)}
                    aria-current={active ? "true" : undefined}
                    className={cn(
                      "block w-full rounded-xl border px-3 py-2 text-left transition-colors",
                      active
                        ? "border-line-strong bg-surface-2"
                        : "border-transparent hover:bg-surface-2",
                    )}
                  >
                    <span className="flex items-center justify-between gap-2">
                      <span className="font-mono text-sm font-medium text-foreground tnum">
                        {snap.snapshot_date}
                      </span>
                      {snap.status !== "done" ? (
                        <Badge tone={snap.status === "failed" ? "bear" : "warn"}>
                          {snap.status}
                        </Badge>
                      ) : null}
                    </span>
                    <span className="mt-0.5 block font-mono text-[11px] text-subtle tnum">
                      rev {snap.revision}
                      {snap.total_value
                        ? ` · ${formatMoney(snap.total_value)}`
                        : ""}
                    </span>
                  </button>
                );
              })}
            </div>
          </aside>

          <div>
            {detailLoading || !detail ? (
              <Skeleton className="h-96 rounded-2xl" />
            ) : (
              <Card padded={false}>
                <div className="flex flex-wrap items-start justify-between gap-4 p-5">
                  <div>
                    <p className="font-mono text-xs text-subtle tnum">
                      {detail.snapshot_date} · revision {detail.revision} ·{" "}
                      {detail.status}
                    </p>
                    <p className="mt-1.5 font-mono text-2xl font-semibold tracking-tight text-foreground tnum">
                      {formatMoney(detail.total_value)}
                    </p>
                    <p
                      className={cn(
                        "mt-0.5 font-mono text-sm tnum",
                        pnlColor(detail.day_pnl),
                      )}
                    >
                      {formatSignedMoney(detail.day_pnl)} (
                      {formatPct(detail.day_pnl_pct)}){" "}
                      <span className="font-sans text-subtle">day</span>
                    </p>
                  </div>
                  {detail.portfolio_agent_json ? (
                    <div className="max-w-md text-right">
                      <Eyebrow>
                        {detail.portfolio_agent_json.verdict.replace(/_/g, " ")}
                      </Eyebrow>
                      <p className="mt-1.5 text-sm leading-6 text-muted">
                        {humanizeFlagText(detail.portfolio_agent_json.headline)}
                      </p>
                    </div>
                  ) : null}
                </div>

                {detail.error ? (
                  <p className="px-5 pb-3 text-xs text-bear">{detail.error}</p>
                ) : null}

                {(detail.metrics_json?.flags?.length ?? 0) > 0 ? (
                  <div className="flex flex-wrap gap-1.5 px-5 pb-4">
                    {detail.metrics_json!.flags.map((flag) => (
                      <Badge key={flag} tone="warn">
                        {flagLabel(flag)}
                      </Badge>
                    ))}
                  </div>
                ) : null}

                <div className="overflow-x-auto border-t border-line">
                  <table className="w-full min-w-[560px] text-left text-sm">
                    <thead>
                      <tr className="border-b border-line bg-surface-2/50">
                        {["Symbol", "1D", "5D", "20D", "Attn", "Day %"].map(
                          (heading) => (
                            <th
                              key={heading}
                              scope="col"
                              className="px-4 py-2.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-subtle"
                            >
                              {heading}
                            </th>
                          ),
                        )}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line">
                      {detail.position_evaluations.map((evaluation) => (
                        <tr
                          key={evaluation.id}
                          className="transition-colors hover:bg-surface-2/60"
                        >
                          <td className="px-4 py-2.5">
                            <Link
                              href={`/v3/positions/${evaluation.position_id}`}
                              className="font-mono font-medium text-foreground underline decoration-line-strong underline-offset-2 hover:decoration-foreground"
                            >
                              {evaluation.symbol}
                            </Link>
                          </td>
                          {[
                            evaluation.bias_1d,
                            evaluation.bias_5d,
                            evaluation.bias_20d,
                          ].map((bias, i) => (
                            <td key={i} className="px-4 py-2.5">
                              <span
                                className={cn(
                                  "rounded px-1.5 py-0.5 text-[10px] capitalize",
                                  biasStyle(bias),
                                )}
                              >
                                {biasLabel(bias)}
                              </span>
                            </td>
                          ))}
                          <td className="px-4 py-2.5 font-mono text-subtle tnum">
                            {evaluation.attention_score ?? "—"}
                          </td>
                          <td
                            className={cn(
                              "px-4 py-2.5 font-mono tnum",
                              pnlColor(evaluation.day_change_pct),
                            )}
                          >
                            {formatPct(evaluation.day_change_pct)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
