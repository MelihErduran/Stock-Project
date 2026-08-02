"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  Alert,
  Button,
  ButtonLink,
  Card,
  EmptyState,
  ProgressBar,
  Segmented,
  Skeleton,
  Spinner,
} from "@/components/ui";
import {
  cancelV3Snapshot,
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
  { key: "value", label: "Value" },
  { key: "weight", label: "Weight" },
  { key: "day", label: "Day %" },
  { key: "unrealized", label: "P&L %" },
];

const POLL_INTERVAL_MS = 2500;
const ACTIVE_REFRESH_KEY = "signalos:v3-active-refresh";

type ActiveRefresh = { portfolioId: string; snapshotId: string };

function readActiveRefresh(): ActiveRefresh | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.sessionStorage.getItem(ACTIVE_REFRESH_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as ActiveRefresh;
    if (!parsed?.portfolioId || !parsed?.snapshotId) return null;
    return parsed;
  } catch {
    return null;
  }
}

function writeActiveRefresh(value: ActiveRefresh | null) {
  if (typeof window === "undefined") return;
  if (!value) {
    window.sessionStorage.removeItem(ACTIVE_REFRESH_KEY);
    return;
  }
  window.sessionStorage.setItem(ACTIVE_REFRESH_KEY, JSON.stringify(value));
}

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

function findRunningSnapshotId(
  detail: V3SnapshotDetail | null,
  snaps: V3SnapshotSummary[],
  stored: ActiveRefresh | null,
  portfolioId: string,
): string | null {
  if (detail?.status === "running") return detail.id;
  const fromHistory = snaps.find((s) => s.status === "running");
  if (fromHistory) return fromHistory.id;
  if (stored && stored.portfolioId === portfolioId) return stored.snapshotId;
  return null;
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
  const [stopping, setStopping] = useState(false);
  const [refreshError, setRefreshError] = useState<string | null>(null);
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(
    null,
  );
  const [activeSnapshotId, setActiveSnapshotId] = useState<string | null>(null);

  const [sort, setSort] = useState<SortKey>("attention");
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const portfolioIdRef = useRef(portfolioId);
  const [digestFailures, setDigestFailures] = useState<V3DigestFailure[]>([]);
  const [entitlements, setEntitlements] = useState<V3Entitlements | null>(null);

  useEffect(() => {
    portfolioIdRef.current = portfolioId;
  }, [portfolioId]);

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

  const clearPolling = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  const finishRefreshing = useCallback(() => {
    clearPolling();
    writeActiveRefresh(null);
    setRefreshing(false);
    setStopping(false);
    setProgress(null);
    setActiveSnapshotId(null);
  }, [clearPolling]);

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
      return { detail, snaps };
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to load";
      if (message.includes("Not found") || message.includes("404")) {
        setSnapshot(null);
        setHistory([]);
        setNoSnapshotYet(true);
      } else {
        setLoadError(message);
      }
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  const startPolling = useCallback(
    (snapshotId: string, portfolio: string) => {
      clearPolling();
      writeActiveRefresh({ portfolioId: portfolio, snapshotId });
      setActiveSnapshotId(snapshotId);
      setRefreshing(true);

      const tick = async () => {
        try {
          const status = await fetchV3SnapshotStatus(snapshotId);
          setProgress({
            done: status.positions_done,
            total: status.positions_total,
          });
          if (status.status === "running") return;

          finishRefreshing();
          if (portfolioIdRef.current === portfolio) {
            await loadSnapshot(portfolio);
          }
          void fetchV3Entitlements()
            .then(setEntitlements)
            .catch(() => undefined);
          if (status.status === "failed") {
            setRefreshError(status.error ?? "Evaluation failed");
          } else {
            setRefreshError(null);
          }
        } catch {
          finishRefreshing();
          setRefreshError("Lost connection while polling evaluation status");
        }
      };

      // Immediate status check so reload shows progress without waiting 2.5s.
      void tick();
      pollRef.current = setInterval(() => {
        void tick();
      }, POLL_INTERVAL_MS);
    },
    [clearPolling, finishRefreshing, loadSnapshot],
  );

  // Resume any in-flight evaluation after reload / remount.
  useEffect(() => {
    if (!portfolioId) return;
    let cancelled = false;

    const resume = async () => {
      const stored = readActiveRefresh();
      if (stored?.portfolioId === portfolioId) {
        // Optimistic UI while we confirm with the API.
        setRefreshing(true);
        setActiveSnapshotId(stored.snapshotId);
      }

      const loaded = await loadSnapshot(portfolioId);
      if (cancelled) return;

      let runningId = findRunningSnapshotId(
        loaded?.detail ?? null,
        loaded?.snaps ?? [],
        stored,
        portfolioId,
      );

      if (runningId && stored?.snapshotId === runningId) {
        // Confirm stored id is still running (may have finished during reload).
        try {
          const status = await fetchV3SnapshotStatus(runningId);
          if (cancelled) return;
          if (status.status !== "running") {
            writeActiveRefresh(null);
            setRefreshing(false);
            setActiveSnapshotId(null);
            setProgress(null);
            return;
          }
          setProgress({
            done: status.positions_done,
            total: status.positions_total,
          });
        } catch {
          if (cancelled) return;
          writeActiveRefresh(null);
          setRefreshing(false);
          setActiveSnapshotId(null);
          runningId = null;
        }
      }

      if (cancelled) return;

      if (runningId) {
        const fromHistory = loaded?.snaps.find((s) => s.id === runningId);
        if (fromHistory) {
          setProgress({
            done: fromHistory.positions_done,
            total: fromHistory.positions_total,
          });
        }
        startPolling(runningId, portfolioId);
      } else if (stored?.portfolioId === portfolioId) {
        writeActiveRefresh(null);
        setRefreshing(false);
        setActiveSnapshotId(null);
        setProgress(null);
      }
    };

    void resume();

    return () => {
      cancelled = true;
      // Only stop the interval — do not clear refreshing/sessionStorage.
      // Full page reload remounts fresh; Strict Mode cleanup must not wipe UI.
      clearPolling();
    };
  }, [portfolioId, loadSnapshot, startPolling, clearPolling]);

  const handleRefresh = useCallback(async () => {
    if (!portfolioId || refreshing) return;
    if (
      entitlements &&
      !entitlements.refresh_unlimited &&
      entitlements.refresh_remaining === 0
    ) {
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
      setProgress({ done: 0, total: 0 });
      startPolling(accepted.snapshot_id, portfolioId);
    } catch (err) {
      finishRefreshing();
      setRefreshError(
        parseQuotaError(err instanceof Error ? err.message : ""),
      );
      void fetchV3Entitlements()
        .then(setEntitlements)
        .catch(() => undefined);
    }
  }, [
    portfolioId,
    refreshing,
    startPolling,
    finishRefreshing,
    entitlements,
  ]);

  const handleStop = useCallback(async () => {
    if (!activeSnapshotId || stopping) return;
    setStopping(true);
    setRefreshError(null);
    try {
      await cancelV3Snapshot(activeSnapshotId);
      finishRefreshing();
      if (portfolioId) {
        await loadSnapshot(portfolioId);
      }
    } catch (err) {
      setStopping(false);
      setRefreshError(
        err instanceof Error ? err.message : "Could not stop evaluation",
      );
    }
  }, [activeSnapshotId, stopping, finishRefreshing, portfolioId, loadSnapshot]);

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
      <EmptyState
        title="No portfolios yet"
        description="Create a portfolio and add your positions (ticker, shares, cost basis) to get a daily multi-horizon read on everything you own."
        action={
          <ButtonLink href="/v3/onboarding" size="lg">
            Start onboarding
          </ButtonLink>
        }
      />
    );
  }

  return (
    <div className="space-y-5">
      {digestFailures.length > 0 ? (
        <Alert tone="warn" title="Morning digest delivery failed">
          {digestFailures.length} recent attempt
          {digestFailures.length === 1 ? "" : "s"}. Latest:{" "}
          {digestFailures[0]?.error_message ?? "unknown error"}. We retry once
          automatically; check SMTP settings if this persists.
        </Alert>
      ) : null}

      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <label htmlFor="portfolio-picker" className="sr-only">
            Portfolio
          </label>
          <select
            id="portfolio-picker"
            value={portfolioId}
            onChange={(event) => setPortfolioId(event.target.value)}
            className="field field-sm w-auto font-medium"
          >
            {portfolios.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.position_count})
              </option>
            ))}
          </select>
          {portfolioId ? (
            <div className="flex items-center gap-1">
              <ButtonLink
                href={`/v3/portfolios/${portfolioId}/settings`}
                variant="ghost"
                size="sm"
              >
                Settings
              </ButtonLink>
              <ButtonLink
                href={`/v3/portfolios/${portfolioId}/history`}
                variant="ghost"
                size="sm"
              >
                History
              </ButtonLink>
            </div>
          ) : null}
        </div>

        {refreshing ? (
          <div className="flex min-w-56 items-center gap-3">
            <div className="min-w-0 flex-1">
              <p className="flex items-center gap-2 text-xs text-muted">
                <Spinner className="size-3" />
                {progress
                  ? `Evaluating ${progress.done}/${progress.total} positions…`
                  : "Evaluation running…"}
              </p>
              <ProgressBar
                className="mt-1.5"
                value={
                  progress && progress.total > 0
                    ? progress.done / progress.total
                    : null
                }
              />
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void handleStop()}
              disabled={stopping || !activeSnapshotId}
            >
              {stopping ? "Stopping…" : "Stop"}
            </Button>
          </div>
        ) : null}
      </div>

      {loading && !refreshing ? (
        <div className="space-y-5">
          <Skeleton className="h-64 w-full rounded-2xl" />
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {[0, 1, 2, 3, 4, 5].map((i) => (
              <Skeleton key={i} className="h-56 rounded-2xl" />
            ))}
          </div>
        </div>
      ) : loadError ? (
        <Alert
          tone="error"
          title="Could not load snapshot"
          action={
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void loadSnapshot(portfolioId)}
            >
              Retry
            </Button>
          }
        >
          {loadError}
        </Alert>
      ) : noSnapshotYet || !snapshot ? (
        <EmptyState
          title="No evaluation yet"
          description="Run the first evaluation to get a per-position multi-horizon read and the portfolio-level risk summary."
          action={
            <>
              {refreshing ? (
                <Button
                  type="button"
                  variant="outline"
                  size="lg"
                  onClick={() => void handleStop()}
                  disabled={stopping || !activeSnapshotId}
                >
                  {stopping ? "Stopping…" : "Stop"}
                </Button>
              ) : null}
              <Button
                type="button"
                size="lg"
                onClick={handleRefresh}
                disabled={
                  refreshing ||
                  (entitlements !== null &&
                    !entitlements.refresh_unlimited &&
                    entitlements.refresh_remaining === 0)
                }
              >
                {refreshing ? <Spinner /> : null}
                {refreshing ? "Evaluating…" : "Evaluate portfolio"}
              </Button>
              <div className="w-full space-y-1">
                {refreshing && progress ? (
                  <p className="font-mono text-xs text-subtle tnum">
                    Evaluating {progress.done}/{progress.total} positions…
                  </p>
                ) : null}
                {entitlements ? (
                  <p className="text-xs text-subtle">
                    {entitlements.refresh_unlimited
                      ? "Unlimited refreshes"
                      : `${entitlements.refresh_remaining} of ${entitlements.refresh_limit} refreshes left today`}
                  </p>
                ) : null}
                {refreshError ? (
                  <p className="text-xs text-bear">{refreshError}</p>
                ) : null}
              </div>
            </>
          }
        />
      ) : (
        <>
          <PortfolioSummaryCard
            snapshot={snapshot}
            history={history}
            onRefresh={handleRefresh}
            onStop={() => void handleStop()}
            refreshing={refreshing}
            stopping={stopping}
            refreshError={refreshError}
            refreshRemaining={entitlements?.refresh_remaining}
            refreshLimit={entitlements?.refresh_limit}
            refreshUnlimited={entitlements?.refresh_unlimited}
          />

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <h2 className="text-base font-semibold tracking-tight text-foreground">
              Positions{" "}
              <span className="font-mono text-sm font-normal text-subtle tnum">
                {sortedEvaluations.length}
              </span>
            </h2>
            <Segmented
              ariaLabel="Sort positions"
              options={SORT_OPTIONS}
              value={sort}
              onChange={setSort}
            />
          </div>

          {sortedEvaluations.length === 0 ? (
            <Card className="border-dashed py-10 text-center">
              <p className="text-sm text-muted">
                This portfolio has no positions. Add holdings in settings, then
                refresh.
              </p>
              <div className="mt-4">
                <ButtonLink
                  href={`/v3/portfolios/${portfolioId}/settings`}
                  variant="outline"
                  size="sm"
                >
                  Add holdings
                </ButtonLink>
              </div>
            </Card>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {sortedEvaluations.map(({ evaluation, metrics }, i) => (
                <Link
                  key={evaluation.id}
                  href={`/v3/positions/${evaluation.position_id}`}
                  className="block animate-fade-up rounded-2xl"
                  style={{ animationDelay: `${Math.min(i, 8) * 40}ms` }}
                >
                  <PositionCard
                    evaluation={evaluation}
                    metricsRow={metrics}
                    interactive
                  />
                </Link>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
