"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import {
  Alert,
  ButtonLink,
  Card,
  Eyebrow,
  Skeleton,
  ThemeToggle,
  Wordmark,
} from "@/components/ui";
import { fetchEvidence, fetchMe } from "@/lib/api";
import type { Evidence, User } from "@/types/signals";

function MetricCard({
  label,
  value,
  sublabel,
}: {
  label: string;
  value: string | number;
  sublabel?: string;
}) {
  return (
    <Card className="transition-colors hover:border-line-strong">
      <Eyebrow>{label}</Eyebrow>
      <p className="mt-2 font-mono text-3xl font-semibold tracking-tight text-foreground tnum">
        {value}
      </p>
      {sublabel ? (
        <p className="mt-1 truncate text-xs text-subtle" title={sublabel}>
          {sublabel}
        </p>
      ) : null}
    </Card>
  );
}

export default function V3AdminEvidencePage() {
  const [user, setUser] = useState<User | null>(null);
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [forbidden, setForbidden] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const me = await fetchMe();
        if (cancelled) return;
        if (me.role !== "admin") {
          setForbidden(true);
          setLoading(false);
          return;
        }
        setUser(me);
      } catch {
        if (!cancelled) {
          window.location.href = "/login?next=/v3/admin/evidence";
        }
        return;
      }

      try {
        const data = await fetchEvidence();
        if (!cancelled) setEvidence(data);
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Unable to load evidence",
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl px-5 py-10 sm:px-6">
        <Skeleton className="h-12 w-64 rounded-xl" />
        <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-28 rounded-2xl" />
          ))}
        </div>
      </div>
    );
  }

  if (forbidden) {
    return (
      <div className="mx-auto max-w-lg px-6 py-24 text-center">
        <h1 className="text-xl font-semibold text-foreground">Forbidden</h1>
        <p className="mt-2 text-sm text-muted">
          Admin role required to view evidence metrics.
        </p>
        <div className="mt-6">
          <ButtonLink href="/v3/dashboard" variant="outline">
            Back to dashboard
          </ButtonLink>
        </div>
      </div>
    );
  }

  const lastSnapshot = evidence?.v3_last_successful_snapshot_at
    ? new Date(evidence.v3_last_successful_snapshot_at).toLocaleString()
    : "—";

  return (
    <div className="flex-1 bg-background">
      <header className="sticky top-0 z-40 border-b border-line glass">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-4 px-5 sm:px-6">
          <div className="flex items-center gap-3">
            <Link href="/v3/dashboard" aria-label="SignalOS dashboard">
              <Wordmark />
            </Link>
            <span aria-hidden="true" className="hidden h-5 w-px bg-line sm:block" />
            <h1 className="hidden text-sm font-medium text-muted sm:block">
              Operations evidence
            </h1>
          </div>
          <div className="flex items-center gap-2">
            {user ? (
              <span className="hidden text-xs text-subtle lg:inline">
                {user.email}
              </span>
            ) : null}
            <ThemeToggle />
            <ButtonLink href="/v3/dashboard" variant="outline" size="sm">
              Dashboard
            </ButtonLink>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-5 py-8 sm:px-6">
        {error ? (
          <Alert tone="error" className="mb-6">
            {error}
          </Alert>
        ) : null}

        {evidence ? (
          <div className="space-y-10">
            <section>
              <Eyebrow>v1 operations</Eyebrow>
              <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <MetricCard
                  label="Agent runs today"
                  value={evidence.agent_runs_today}
                  sublabel={`${evidence.agent_runs_total} total`}
                />
                <MetricCard
                  label="Signals generated"
                  value={evidence.signals_generated_today}
                  sublabel={`${evidence.signals_generated_total} total`}
                />
                <MetricCard
                  label="Alerts sent"
                  value={evidence.alerts_sent_today}
                  sublabel={`${evidence.alerts_sent_total} total`}
                />
                <MetricCard
                  label="Agent outputs"
                  value={evidence.agent_outputs_total}
                />
                <MetricCard
                  label="Risk blocks"
                  value={evidence.risk_blocks_triggered}
                />
                <MetricCard
                  label="News analyzed"
                  value={evidence.news_articles_analyzed}
                />
                <MetricCard label="Active users" value={evidence.active_users} />
                <MetricCard
                  label="Testimonials"
                  value={evidence.feedback_count}
                />
              </div>
            </section>

            <section>
              <Eyebrow>v3 portfolio evaluator</Eyebrow>
              <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <MetricCard
                  label="Active portfolios"
                  value={evidence.v3_active_portfolios ?? 0}
                />
                <MetricCard
                  label="Total positions"
                  value={evidence.v3_total_positions ?? 0}
                />
                <MetricCard
                  label="Snapshots today"
                  value={evidence.v3_snapshots_today ?? 0}
                />
                <MetricCard
                  label="Cache hits today"
                  value={evidence.v3_cache_hits_today ?? 0}
                />
                <MetricCard
                  label="Cache misses today"
                  value={evidence.v3_cache_misses_today ?? 0}
                />
                <MetricCard
                  label="Digest sent today"
                  value={evidence.v3_digest_sent_today ?? 0}
                />
                <MetricCard
                  label="Digest failed today"
                  value={evidence.v3_digest_failed_today ?? 0}
                />
                <MetricCard
                  label="Position eval failures"
                  value={evidence.v3_position_eval_failures_today ?? 0}
                />
                <MetricCard
                  label="Last successful snapshot"
                  value={lastSnapshot === "—" ? "—" : "✓"}
                  sublabel={lastSnapshot}
                />
              </div>
            </section>
          </div>
        ) : null}
      </main>
    </div>
  );
}
