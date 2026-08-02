"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import {
  Alert,
  Badge,
  ButtonLink,
  Skeleton,
  ThemeToggle,
  Wordmark,
} from "@/components/ui";
import { ComplianceDisclaimer } from "@/components/v3/ComplianceDisclaimer";
import { PortfolioSummaryCard } from "@/components/v3/PortfolioSummaryCard";
import { PositionCard } from "@/components/v3/PositionCard";
import { fetchV3Demo } from "@/lib/api";
import type {
  V3Metrics,
  V3MetricsPositionRow,
  V3PortfolioAgent,
  V3SnapshotDetail,
} from "@/types/v3";

function normalizeDemoSnapshot(raw: V3SnapshotDetail): V3SnapshotDetail {
  const metricsRaw = (raw.metrics_json ?? {}) as Record<string, unknown>;
  const sectors = metricsRaw.sectors as
    | Array<{ sector?: string; weight?: number }>
    | undefined;
  const sector_exposure: Record<string, number> = {
    ...((metricsRaw.sector_exposure as Record<string, number>) ?? {}),
  };
  if (sectors) {
    for (const row of sectors) {
      if (row.sector && typeof row.weight === "number") {
        sector_exposure[row.sector] = row.weight * 100;
      }
    }
  }

  const positionsRaw = (metricsRaw.positions as Array<Record<string, unknown>>) ?? [];
  const positions: V3MetricsPositionRow[] = positionsRaw.map((row) => {
    const weight =
      typeof row.weight_pct === "number"
        ? row.weight_pct
        : typeof row.weight === "number"
          ? row.weight * 100
          : 0;
    const value =
      typeof row.value === "number"
        ? row.value
        : typeof row.market_value === "number"
          ? row.market_value
          : 0;
    return {
      symbol: String(row.symbol ?? ""),
      shares: typeof row.shares === "number" ? row.shares : 0,
      price: typeof row.price === "number" ? row.price : 0,
      value,
      weight_pct: weight,
      day_pnl: typeof row.day_pnl === "number" ? row.day_pnl : null,
      day_change_pct:
        typeof row.day_change_pct === "number"
          ? row.day_change_pct
          : typeof row.day_pnl_pct === "number"
            ? row.day_pnl_pct
            : null,
      cost_basis: typeof row.cost_basis === "number" ? row.cost_basis : 0,
      unrealized_pnl:
        typeof row.unrealized_pnl === "number" ? row.unrealized_pnl : 0,
      sector: typeof row.sector === "string" ? row.sector : "Unknown",
      industry: typeof row.industry === "string" ? row.industry : null,
      macro_tag: typeof row.macro_tag === "string" ? row.macro_tag : "unknown",
    };
  });

  const concentrationRaw = (metricsRaw.concentration ?? {}) as Record<
    string,
    number
  >;
  const metrics: V3Metrics = {
    total_value: Number(raw.total_value ?? 0),
    day_pnl: raw.day_pnl != null ? Number(raw.day_pnl) : null,
    day_pnl_pct: raw.day_pnl_pct != null ? Number(raw.day_pnl_pct) : null,
    total_unrealized_pnl: Number(raw.total_unrealized_pnl ?? 0),
    total_unrealized_pct:
      raw.total_unrealized_pct != null ? Number(raw.total_unrealized_pct) : null,
    positions,
    concentration: {
      top1_pct: (concentrationRaw.top1_pct ?? concentrationRaw.top1_weight ?? 0) *
        (concentrationRaw.top1_pct != null ? 1 : 100),
      top3_pct: (concentrationRaw.top3_pct ?? concentrationRaw.top3_weight ?? 0) *
        (concentrationRaw.top3_pct != null ? 1 : 100),
      top5_pct: concentrationRaw.top5_pct ?? 0,
      herfindahl: concentrationRaw.herfindahl ?? 0,
    },
    sector_exposure,
    sector_unknown_weight_pct:
      typeof metricsRaw.sector_unknown_weight_pct === "number"
        ? metricsRaw.sector_unknown_weight_pct
        : 0,
    sector_footnote:
      typeof metricsRaw.sector_footnote === "string"
        ? metricsRaw.sector_footnote
        : null,
    macro_exposure: (metricsRaw.macro_exposure as Record<string, number>) ?? {},
    earnings_cluster: (metricsRaw.earnings_cluster as V3Metrics["earnings_cluster"]) ?? {
      count: 0,
      weight_pct: 0,
      symbols: [],
      window_days: 7,
    },
    flags: Array.isArray(metricsRaw.flags)
      ? (metricsRaw.flags as string[])
      : [],
    as_of: typeof metricsRaw.as_of === "string" ? metricsRaw.as_of : raw.evaluated_at,
  };

  const agentRaw = raw.portfolio_agent_json;
  const agent: V3PortfolioAgent | null = agentRaw
    ? {
        agent_name: agentRaw.agent_name,
        headline: agentRaw.headline,
        verdict: agentRaw.verdict,
        confidence:
          typeof agentRaw.confidence === "number" ? agentRaw.confidence : 0.7,
        sections: agentRaw.sections,
        risk_flags: agentRaw.risk_flags ?? [],
        compliance_note: agentRaw.compliance_note ?? "",
      }
    : null;

  return {
    ...raw,
    metrics_json: metrics,
    portfolio_agent_json: agent,
  };
}

export default function V3DemoPage() {
  const [snapshot, setSnapshot] = useState<V3SnapshotDetail | null>(null);
  const [portfolioName, setPortfolioName] = useState("Demo");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    void fetchV3Demo()
      .then((data) => {
        if (cancelled) return;
        setPortfolioName(data.portfolio.name);
        setSnapshot(normalizeDemoSnapshot(data.snapshot));
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load demo");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const sorted = useMemo(() => {
    if (!snapshot) return [];
    const metricsBySymbol = new Map(
      (snapshot.metrics_json?.positions ?? []).map((row) => [
        row.symbol.toUpperCase(),
        row,
      ]),
    );
    return [...snapshot.position_evaluations]
      .sort(
        (a, b) => (b.attention_score ?? 0) - (a.attention_score ?? 0),
      )
      .map((evaluation) => ({
        evaluation,
        metrics: metricsBySymbol.get(evaluation.symbol.toUpperCase()),
      }));
  }, [snapshot]);

  return (
    <div className="flex flex-1 flex-col bg-background">
      <header className="sticky top-0 z-40 border-b border-line glass">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-4 px-5 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <Link href="/" aria-label="SignalOS home">
              <Wordmark />
            </Link>
            <span aria-hidden="true" className="hidden h-5 w-px bg-line sm:block" />
            <Badge tone="brand">Demo</Badge>
          </div>
          <div className="flex items-center gap-2">
            <ThemeToggle />
            <ButtonLink href="/login" variant="ghost" size="sm">
              Sign in
            </ButtonLink>
            <ButtonLink
              href="/signup?next=/v3/onboarding"
              variant="accent"
              size="sm"
            >
              Use your own portfolio
            </ButtonLink>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 space-y-5 px-5 py-7 sm:px-6">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-foreground">
            {portfolioName}
          </h1>
          <p className="mt-1 text-sm text-muted">
            A baked sample portfolio — no signup, read-only, refresh disabled.
          </p>
        </div>

        {loading ? (
          <div className="space-y-5">
            <Skeleton className="h-64 w-full rounded-2xl" />
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {[0, 1, 2, 3, 4, 5].map((i) => (
                <Skeleton key={i} className="h-56 rounded-2xl" />
              ))}
            </div>
          </div>
        ) : error ? (
          <Alert tone="error" title="Could not load the demo portfolio">
            {error}
          </Alert>
        ) : snapshot ? (
          <>
            <PortfolioSummaryCard
              snapshot={snapshot}
              history={[]}
              onRefresh={() => undefined}
              refreshing={false}
              refreshError={null}
              readOnly
            />
            <h2 className="pt-1 text-base font-semibold tracking-tight text-foreground">
              Positions{" "}
              <span className="font-mono text-sm font-normal text-subtle tnum">
                {sorted.length}
              </span>
            </h2>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {sorted.map(({ evaluation, metrics }, i) => (
                <div
                  key={evaluation.id}
                  className="animate-fade-up"
                  style={{ animationDelay: `${Math.min(i, 8) * 40}ms` }}
                >
                  <PositionCard evaluation={evaluation} metricsRow={metrics} />
                </div>
              ))}
            </div>
          </>
        ) : null}
      </main>

      <footer className="border-t border-line bg-surface">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-5 sm:px-6">
          <ComplianceDisclaimer className="max-w-3xl text-xs leading-5 text-subtle" />
          <ButtonLink href="/signup?next=/v3/onboarding" variant="outline" size="sm">
            Create a free account
          </ButtonLink>
        </div>
      </footer>
    </div>
  );
}
