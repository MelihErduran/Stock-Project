"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  fetchV3DigestFailures,
  fetchV3Entitlements,
  fetchV3LatestSnapshot,
  fetchV3SnapshotStatus,
  fetchV3Snapshots,
  refreshV3Portfolio,
} from "@/lib/api";
import type {
  V3DigestFailure,
  V3Entitlements,
  V3PortfolioSummary,
  V3SnapshotDetail,
  V3SnapshotSummary,
} from "@/types/v3";

import { PortfolioSummaryCard } from "./PortfolioSummaryCard";
import { PositionCard } from "./PositionCard";

type SortKey = "attention" | "value" | "weight" | "day" | "unrealized";

const SORT_OPTIONS: { key: SortKey; label: string }[] = [
  { key: "attention", label: "Attention" },
  { key: "value", label: "$ Value" },
  { key: "weight", label: "Weight" },
  { key: "day", label: "Day %" },
  { key: "unrealized", label: "Unrealized %" },
];

const POLL_INTERVAL_MS = 2500;

function parseQuotaError(message: string): string {
  try {
    const body = JSON.parse(message);
    const detail = body?.detail;
    if (detail?.message) {
      return `${detail.message} (used ${detail.used}/${detail.limit} today)`;
    }
    if (typeof detail === "string") return detail;
  } catch {
    // fall through to raw message
  }
  return message || "Refresh failed";
}

type Props = {
  portfolios: V3PortfolioSummary[];
};

export function V3Dashboard({ portfolios }: Props) {
  const [portfolioId, setPortfolioId] = useState<string>(
    portfolios[0]?.id ?? "",
  );
  const [snapshot, setSnapshot] = useState<V3SnapshotDetail | null>(null);
  const [history, setHistory] = useState<V3SnapshotSummary[]>([]);
  const [loading, setLoading] = useState(portfolios.length > 0);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [noSnapshotYet, setNoSnapshotYet] = useState(false);

  const [refreshing, setRefreshing] = useState(false);
  const [refreshError, setRefreshError] = useState<string | null>(null);
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(
    null,
  );

  const [sort, setSort] = useState<SortKey>("attention");
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const [digestFailures, setDigestFailures] = useState<V3DigestFailure[]>([]);
  const [entitlements, setEntitlements] = useState<V3Entitlements | null>(null);

  useEffect(() => {
    let cancelled = false;
    void fetchV3DigestFailures()
      .then((items) => {
        if (!cancelled) setDigestFailures(items);
      })
      .catch(() => {
        if (!cancelled) setDigestFailures([]);
      });
    void fetchV3Entitlements()
      .then((ents) => {
        if (!cancelled) setEntitlements(ents);
      })
      .catch(() => {
        if (!cancelled) setEntitlements(null);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const loadSnapshot = useCallback(async (id: string) => {
    setLoading(true);
    setLoadError(null);
    setNoSnapshotYet(false);
    try {
      const [detail, snaps] = await Promise.all([
        fetchV3LatestSnapshot(id),
        fetchV3Snapshots(id, 30),
      ]);
      setSnapshot(detail);
      setHistory(snaps);
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to load";
      if (message.includes("Not found") || message.includes("404")) {
        setSnapshot(null);
        setHistory([]);
        setNoSnapshotYet(true);
      } else {
        setLoadError(message);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!portfolioId) return;
    // Defer to avoid synchronous setState inside the effect body.
    const timer = setTimeout(() => {
      void loadSnapshot(portfolioId);
    }, 0);
    return () => {
      clearTimeout(timer);
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [portfolioId, loadSnapshot]);

  const stopPolling = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
    setRefreshing(false);
    setProgress(null);
  }, []);

  const handleRefresh = useCallback(async () => {
    if (!portfolioId || refreshing) return;
    if (entitlements && entitlements.refresh_remaining === 0) {
      setRefreshError(
        "Daily refresh limit reached. Nightly evaluation still runs; upgrade for more on-demand refreshes.",
      );
      return;
    }
    setRefreshing(true);
    setRefreshError(null);
    setProgress(null);
    try {
      const accepted = await refreshV3Portfolio(portfolioId);
      pollRef.current = setInterval(async () => {
        try {
          const status = await fetchV3SnapshotStatus(accepted.snapshot_id);
          setProgress({
            done: status.positions_done,
            total: status.positions_total,
          });
          if (status.status !== "running") {
            stopPolling();
            await loadSnapshot(portfolioId);
            void fetchV3Entitlements()
              .then(setEntitlements)
              .catch(() => undefined);
            if (status.status === "failed") {
              setRefreshError(status.error ?? "Evaluation failed");
            }
          }
        } catch {
          stopPolling();
          setRefreshError("Lost connection while polling evaluation status");
        }
      }, POLL_INTERVAL_MS);
    } catch (err) {
      setRefreshing(false);
      setRefreshError(
        parseQuotaError(err instanceof Error ? err.message : ""),
      );
      void fetchV3Entitlements()
        .then(setEntitlements)
        .catch(() => undefined);
    }
  }, [portfolioId, refreshing, stopPolling, loadSnapshot, entitlements]);

  const sortedEvaluations = useMemo(() => {
    if (!snapshot) return [];
    const metricsBySymbol = new Map(
      (snapshot.metrics_json?.positions ?? []).map((row) => [row.symbol, row]),
    );
    const rows = snapshot.position_evaluations.map((evaluation) => ({
      evaluation,
      metrics: metricsBySymbol.get(evaluation.symbol.toUpperCase()),
    }));

    const num = (v: string | number | null | undefined) => {
      const n = typeof v === "string" ? Number(v) : (v ?? Number.NEGATIVE_INFINITY);
      return Number.isFinite(n) ? n : Number.NEGATIVE_INFINITY;
    };

    rows.sort((a, b) => {
      switch (sort) {
        case "value":
          return num(b.metrics?.value) - num(a.metrics?.value);
        case "weight":
          return num(b.metrics?.weight_pct) - num(a.metrics?.weight_pct);
        case "day":
          return (
            Math.abs(num(b.evaluation.day_change_pct)) -
            Math.abs(num(a.evaluation.day_change_pct))
          );
        case "unrealized":
          return (
            num(b.evaluation.unrealized_pnl_pct) -
            num(a.evaluation.unrealized_pnl_pct)
          );
        case "attention":
        default:
          return (
            (b.evaluation.attention_score ?? 0) -
            (a.evaluation.attention_score ?? 0)
          );
      }
    });
    return rows;
  }, [snapshot, sort]);

  if (portfolios.length === 0) {
    return (
      <div className="rounded-2xl border border-dashed border-zinc-300 px-6 py-16 text-center dark:border-zinc-700">
        <h2 className="text-lg font-semibold text-zinc-950 dark:text-zinc-50">
          No portfolios yet
        </h2>
        <p className="mx-auto mt-2 max-w-md text-sm text-zinc-500">
          Create a portfolio and add your positions (ticker, shares, cost
          basis) to get a daily multi-horizon read on everything you own.
        </p>
        <Link
          href="/v3/onboarding"
          className="mt-5 inline-block rounded-lg bg-zinc-900 px-5 py-2 text-sm font-medium text-white hover:bg-zinc-700 dark:bg-zinc-100 dark:text-zinc-900"
        >
          Start onboarding
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {digestFailures.length > 0 ? (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-100">
          Morning digest delivery failed for {digestFailures.length} recent
          attempt
          {digestFailures.length === 1 ? "" : "s"}. Latest:{" "}
          {digestFailures[0]?.error_message ?? "unknown error"}. We retry once
          automatically; check SMTP settings if this persists.
        </div>
      ) : null}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <label
            htmlFor="portfolio-picker"
            className="text-sm font-medium text-zinc-700 dark:text-zinc-300"
          >
            Portfolio
          </label>
          <select
            id="portfolio-picker"
            value={portfolioId}
            onChange={(event) => setPortfolioId(event.target.value)}
            className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-sm text-zinc-900 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
          >
            {portfolios.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.position_count})
              </option>
            ))}
          </select>
          {portfolioId ? (
            <div className="flex gap-3 text-xs">
              <Link
                href={`/v3/portfolios/${portfolioId}/settings`}
                className="text-zinc-500 underline"
              >
                Settings
              </Link>
              <Link
                href={`/v3/portfolios/${portfolioId}/history`}
                className="text-zinc-500 underline"
              >
                History
              </Link>
            </div>
          ) : null}
        </div>

        {refreshing && progress ? (
          <p className="text-sm text-zinc-500">
            Evaluating {progress.done}/{progress.total} positions…
          </p>
        ) : null}
      </div>

      {loading ? (
        <div className="rounded-2xl border border-zinc-200 bg-white px-6 py-16 text-center text-sm text-zinc-500 dark:border-zinc-800 dark:bg-zinc-950">
          Loading latest snapshot…
        </div>
      ) : loadError ? (
        <div className="rounded-2xl border border-red-200 bg-red-50 px-6 py-8 text-center dark:border-red-900 dark:bg-red-950">
          <p className="text-sm font-medium text-red-700 dark:text-red-300">
            Could not load snapshot
          </p>
          <p className="mt-1 text-xs text-red-600 dark:text-red-400">
            {loadError}
          </p>
          <button
            type="button"
            onClick={() => void loadSnapshot(portfolioId)}
            className="mt-4 rounded-lg border border-red-300 px-4 py-1.5 text-sm text-red-700 hover:bg-red-100 dark:border-red-800 dark:text-red-300"
          >
            Retry
          </button>
        </div>
      ) : noSnapshotYet || !snapshot ? (
        <div className="rounded-2xl border border-dashed border-zinc-300 px-6 py-16 text-center dark:border-zinc-700">
          <h2 className="text-lg font-semibold text-zinc-950 dark:text-zinc-50">
            No evaluation yet
          </h2>
          <p className="mx-auto mt-2 max-w-md text-sm text-zinc-500">
            Run the first evaluation to get a per-position multi-horizon read
            and the portfolio-level risk summary.
          </p>
          <button
            type="button"
            onClick={handleRefresh}
            disabled={
              refreshing ||
              (entitlements !== null && entitlements.refresh_remaining === 0)
            }
            className="mt-5 rounded-lg bg-zinc-900 px-5 py-2 text-sm font-medium text-white hover:bg-zinc-700 disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
          >
            {refreshing ? "Evaluating…" : "Evaluate portfolio"}
          </button>
          {entitlements ? (
            <p className="mt-2 text-xs text-zinc-500">
              {entitlements.refresh_remaining} of {entitlements.refresh_limit}{" "}
              refreshes left today
            </p>
          ) : null}
          {refreshError ? (
            <p className="mt-3 text-xs text-red-500">{refreshError}</p>
          ) : null}
        </div>
      ) : (
        <>
          <PortfolioSummaryCard
            snapshot={snapshot}
            history={history}
            onRefresh={handleRefresh}
            refreshing={refreshing}
            refreshError={refreshError}
            refreshRemaining={entitlements?.refresh_remaining}
            refreshLimit={entitlements?.refresh_limit}
          />

          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-lg font-semibold text-zinc-950 dark:text-zinc-50">
              Positions
            </h2>
            <div className="flex items-center gap-1 rounded-lg border border-zinc-200 bg-white p-0.5 dark:border-zinc-800 dark:bg-zinc-950">
              {SORT_OPTIONS.map((option) => (
                <button
                  key={option.key}
                  type="button"
                  onClick={() => setSort(option.key)}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                    sort === option.key
                      ? "bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900"
                      : "text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100"
                  }`}
                >
                  {option.label}
                </button>
              ))}
            </div>
          </div>

          {sortedEvaluations.length === 0 ? (
            <div className="rounded-xl border border-dashed border-zinc-300 px-6 py-12 text-center text-sm text-zinc-500 dark:border-zinc-700">
              This portfolio has no positions. Add holdings in settings, then
              refresh.
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {sortedEvaluations.map(({ evaluation, metrics }) => (
                <Link
                  key={evaluation.id}
                  href={`/v3/positions/${evaluation.position_id}`}
                  className="block"
                >
                  <PositionCard evaluation={evaluation} metricsRow={metrics} />
                </Link>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
