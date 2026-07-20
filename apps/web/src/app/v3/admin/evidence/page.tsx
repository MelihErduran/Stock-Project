"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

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
    <div className="rounded-xl border border-zinc-200 bg-white px-5 py-4 dark:border-zinc-800 dark:bg-zinc-950">
      <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
        {label}
      </p>
      <p className="mt-2 text-3xl font-semibold tabular-nums text-zinc-950 dark:text-zinc-50">
        {value}
      </p>
      {sublabel ? (
        <p className="mt-1 text-sm text-zinc-500">{sublabel}</p>
      ) : null}
    </div>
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
      <div className="px-6 py-16 text-center text-sm text-zinc-500">
        Loading evidence…
      </div>
    );
  }

  if (forbidden) {
    return (
      <div className="mx-auto max-w-lg px-6 py-16 text-center">
        <h1 className="text-xl font-semibold text-zinc-950 dark:text-zinc-50">
          Forbidden
        </h1>
        <p className="mt-2 text-sm text-zinc-500">
          Admin role required to view evidence metrics.
        </p>
        <Link href="/v3/dashboard" className="mt-4 inline-block text-sm underline">
          Back to dashboard
        </Link>
      </div>
    );
  }

  const lastSnapshot = evidence?.v3_last_successful_snapshot_at
    ? new Date(evidence.v3_last_successful_snapshot_at).toLocaleString()
    : "—";

  return (
    <div className="min-h-full bg-zinc-50 px-6 py-8 font-sans dark:bg-black">
      <div className="mx-auto max-w-6xl">
        <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-xs font-medium uppercase tracking-[0.2em] text-zinc-500">
              SignalOS · Admin Evidence
            </p>
            <h1 className="mt-1 text-2xl font-semibold text-zinc-950 dark:text-zinc-50">
              Operations dashboard
            </h1>
            {user ? (
              <p className="mt-1 text-sm text-zinc-500">{user.email}</p>
            ) : null}
          </div>
          <div className="flex gap-4 text-sm">
            <Link
              href="/v3/dashboard"
              className="font-medium text-zinc-600 underline dark:text-zinc-400"
            >
              Dashboard
            </Link>
            <Link
              href="/evidence"
              className="font-medium text-zinc-600 underline dark:text-zinc-400"
            >
              Classic evidence
            </Link>
          </div>
        </div>

        {error ? (
          <div className="mb-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        ) : null}

        {evidence ? (
          <>
            <section className="mb-8">
              <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-zinc-500">
                v1 operations
              </h2>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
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

            <section className="mb-8">
              <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-zinc-500">
                v3 portfolio evaluator
              </h2>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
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
          </>
        ) : null}
      </div>
    </div>
  );
}
