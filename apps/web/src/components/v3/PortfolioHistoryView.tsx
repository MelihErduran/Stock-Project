"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { fetchV3Snapshot, fetchV3Snapshots } from "@/lib/api";
import type { V3SnapshotDetail, V3SnapshotSummary } from "@/types/v3";

import {
  biasLabel,
  biasStyle,
  formatMoney,
  formatPct,
  formatSignedMoney,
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
    return <p className="text-sm text-zinc-500">Loading history…</p>;
  }

  return (
    <div className="space-y-6">
      <div>
        <Link href="/v3/dashboard" className="text-xs text-zinc-500 underline">
          ← Dashboard
        </Link>
        <h2 className="mt-2 text-2xl font-semibold text-zinc-950 dark:text-zinc-50">
          Snapshot history
        </h2>
        <p className="text-sm text-zinc-500">
          Latest revision per date · read-only inspection
        </p>
      </div>

      {error ? (
        <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      ) : null}

      {byDate.length === 0 ? (
        <p className="rounded-xl border border-dashed border-zinc-300 px-4 py-10 text-center text-sm text-zinc-500 dark:border-zinc-700">
          No snapshots yet. Evaluate the portfolio from the dashboard.
        </p>
      ) : (
        <div className="grid gap-6 lg:grid-cols-[240px_1fr]">
          <aside className="space-y-1">
            {byDate.map((snap) => (
              <button
                key={snap.id}
                type="button"
                onClick={() => setSelectedId(snap.id)}
                className={`block w-full rounded-lg px-3 py-2 text-left text-sm transition ${
                  selectedId === snap.id
                    ? "bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900"
                    : "hover:bg-zinc-100 dark:hover:bg-zinc-900"
                }`}
              >
                <span className="font-medium">{snap.snapshot_date}</span>
                <span className="mt-0.5 block text-[11px] opacity-70">
                  rev {snap.revision} · {snap.status}
                  {snap.total_value ? ` · ${formatMoney(snap.total_value)}` : ""}
                </span>
              </button>
            ))}
          </aside>

          <div>
            {detailLoading || !detail ? (
              <p className="text-sm text-zinc-500">Loading snapshot…</p>
            ) : (
              <div className="space-y-4 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="text-xs text-zinc-500">
                      {detail.snapshot_date} · revision {detail.revision} ·{" "}
                      {detail.status}
                    </p>
                    <p className="mt-1 text-2xl font-semibold text-zinc-950 dark:text-zinc-50">
                      {formatMoney(detail.total_value)}
                    </p>
                    <p className={`text-sm ${pnlColor(detail.day_pnl)}`}>
                      {formatSignedMoney(detail.day_pnl)} (
                      {formatPct(detail.day_pnl_pct)}) day
                    </p>
                  </div>
                  {detail.portfolio_agent_json ? (
                    <div className="max-w-md text-right">
                      <p className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                        {detail.portfolio_agent_json.verdict.replace(/_/g, " ")}
                      </p>
                      <p className="mt-1 text-sm text-zinc-700 dark:text-zinc-300">
                        {detail.portfolio_agent_json.headline}
                      </p>
                    </div>
                  ) : null}
                </div>

                {detail.error ? (
                  <p className="text-xs text-red-500">{detail.error}</p>
                ) : null}

                {(detail.metrics_json?.flags?.length ?? 0) > 0 ? (
                  <div className="flex flex-wrap gap-1.5">
                    {detail.metrics_json!.flags.map((flag) => (
                      <span
                        key={flag}
                        className="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                      >
                        {flag.replace(/_/g, " ")}
                      </span>
                    ))}
                  </div>
                ) : null}

                <div className="overflow-x-auto border-t border-zinc-100 pt-4 dark:border-zinc-900">
                  <table className="w-full min-w-[520px] text-left text-sm">
                    <thead className="text-[11px] uppercase tracking-wider text-zinc-400">
                      <tr>
                        <th className="py-1.5">Symbol</th>
                        <th className="py-1.5">1D</th>
                        <th className="py-1.5">5D</th>
                        <th className="py-1.5">20D</th>
                        <th className="py-1.5">Attn</th>
                        <th className="py-1.5">Day %</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-zinc-100 dark:divide-zinc-900">
                      {detail.position_evaluations.map((evaluation) => (
                        <tr key={evaluation.id}>
                          <td className="py-2">
                            <Link
                              href={`/v3/positions/${evaluation.position_id}`}
                              className="font-medium underline"
                            >
                              {evaluation.symbol}
                            </Link>
                          </td>
                          <td className="py-2">
                            <span
                              className={`rounded px-1.5 py-0.5 text-[10px] ${biasStyle(evaluation.bias_1d)}`}
                            >
                              {biasLabel(evaluation.bias_1d)}
                            </span>
                          </td>
                          <td className="py-2">
                            <span
                              className={`rounded px-1.5 py-0.5 text-[10px] ${biasStyle(evaluation.bias_5d)}`}
                            >
                              {biasLabel(evaluation.bias_5d)}
                            </span>
                          </td>
                          <td className="py-2">
                            <span
                              className={`rounded px-1.5 py-0.5 text-[10px] ${biasStyle(evaluation.bias_20d)}`}
                            >
                              {biasLabel(evaluation.bias_20d)}
                            </span>
                          </td>
                          <td className="py-2 text-zinc-500">
                            {evaluation.attention_score ?? "—"}
                          </td>
                          <td className={`py-2 ${pnlColor(evaluation.day_change_pct)}`}>
                            {formatPct(evaluation.day_change_pct)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
