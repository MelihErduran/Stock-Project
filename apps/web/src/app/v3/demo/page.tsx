"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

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
    <div className="min-h-full bg-zinc-50 font-sans dark:bg-black">
      <header className="border-b border-zinc-200 bg-white px-6 py-4 dark:border-zinc-800 dark:bg-zinc-950">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-xs font-medium uppercase tracking-[0.2em] text-zinc-500">
              SignalOS · Demo
            </p>
            <h1 className="text-xl font-semibold text-zinc-950 dark:text-zinc-50">
              {portfolioName}
            </h1>
            <p className="mt-1 text-sm text-zinc-500">
              No signup required — baked sample portfolio.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <Link
              href="/signup?next=/v3/onboarding"
              className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-700 dark:bg-zinc-100 dark:text-zinc-900"
            >
              Sign up for your portfolio
            </Link>
            <Link
              href="/"
              className="text-sm font-medium text-zinc-600 underline dark:text-zinc-400"
            >
              Home
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-6 py-6">
        {loading ? (
          <p className="py-16 text-center text-sm text-zinc-500">
            Loading demo portfolio…
          </p>
        ) : error ? (
          <p className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </p>
        ) : snapshot ? (
          <>
            <PortfolioSummaryCard
              snapshot={snapshot}
              history={[]}
              onRefresh={() => undefined}
              refreshing={false}
              refreshError={null}
            />
            <h2 className="text-lg font-semibold text-zinc-950 dark:text-zinc-50">
              Positions
            </h2>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {sorted.map(({ evaluation, metrics }) => (
                <PositionCard
                  key={evaluation.id}
                  evaluation={evaluation}
                  metricsRow={metrics}
                />
              ))}
            </div>
          </>
        ) : null}
      </main>

      <footer className="border-t border-zinc-200 bg-white px-6 py-4 dark:border-zinc-800 dark:bg-zinc-950">
        <ComplianceDisclaimer />
      </footer>
    </div>
  );
}
