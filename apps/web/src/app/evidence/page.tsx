import Link from "next/link";

import { AddFeedbackForm } from "@/components/evidence/AddFeedbackForm";
import { EvidenceSettingsForm } from "@/components/evidence/EvidenceSettingsForm";
import { fetchEvidence } from "@/lib/api";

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

export default async function EvidencePage() {
  let error: string | null = null;
  let evidence: Awaited<ReturnType<typeof fetchEvidence>> | null = null;

  try {
    evidence = await fetchEvidence();
  } catch (err) {
    error =
      err instanceof Error ? err.message : "Unable to load evidence from API";
  }

  const revenue = evidence ? Number(evidence.revenue_total) : 0;

  return (
    <div className="min-h-full bg-zinc-50 px-6 py-8 font-sans dark:bg-black">
      <div className="mx-auto max-w-6xl">
        <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-xs font-medium uppercase tracking-[0.2em] text-zinc-500">
              SignalOS · Hackathon Evidence
            </p>
            <h1 className="mt-1 text-2xl font-semibold text-zinc-950 dark:text-zinc-50">
              AI Operations Dashboard
            </h1>
            <p className="mt-1 text-sm text-zinc-500">
              Screenshot-ready metrics for XPRIZE / Google submission
            </p>
          </div>
          <div className="flex gap-4 text-sm">
            <Link href="/dashboard" className="font-medium text-zinc-600 underline dark:text-zinc-400">
              Dashboard
            </Link>
            <Link
              href="/admin"
              className="font-medium text-zinc-600 underline dark:text-zinc-400"
            >
              Admin logs
            </Link>
          </div>
        </div>

        {error ? (
          <div className="mb-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
            {error}
          </div>
        ) : null}

        {evidence ? (
          <>
            <section className="mb-8">
              <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-zinc-500">
                Operations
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
                  sublabel="All agent invocations"
                />
                <MetricCard
                  label="Risk blocks"
                  value={evidence.risk_blocks_triggered}
                  sublabel="Watch-only signals"
                />
                <MetricCard
                  label="News analyzed"
                  value={evidence.news_articles_analyzed}
                  sublabel="Sources cited by news agent"
                />
              </div>
            </section>

            <section className="mb-8">
              <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-zinc-500">
                Business evidence
              </h2>
              <div className="grid gap-3 sm:grid-cols-3">
                <MetricCard label="Active users" value={evidence.active_users} />
                <MetricCard
                  label="Revenue total"
                  value={`$${revenue.toLocaleString(undefined, {
                    minimumFractionDigits: 0,
                    maximumFractionDigits: 2,
                  })}`}
                />
                <MetricCard
                  label="Testimonials"
                  value={evidence.feedback_count}
                />
              </div>
            </section>

            {evidence.agent_runs_by_day.length > 0 ? (
              <section className="mb-8">
                <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-zinc-500">
                  Agent runs (last 7 days)
                </h2>
                <div className="flex flex-wrap gap-2">
                  {evidence.agent_runs_by_day.map((day) => (
                    <div
                      key={day.date}
                      className="rounded-lg border border-zinc-200 bg-white px-3 py-2 text-sm dark:border-zinc-800 dark:bg-zinc-950"
                    >
                      <span className="text-zinc-500">{day.date}</span>
                      <span className="ml-2 font-semibold text-zinc-900 dark:text-zinc-100">
                        {day.count}
                      </span>
                    </div>
                  ))}
                </div>
              </section>
            ) : null}

            <section className="mb-8 grid gap-4 lg:grid-cols-2">
              <EvidenceSettingsForm
                activeUsers={evidence.active_users}
                revenueTotal={evidence.revenue_total}
              />
              <AddFeedbackForm />
            </section>

            <section>
              <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-zinc-500">
                Recent testimonials
              </h2>
              {evidence.feedback_recent.length === 0 ? (
                <div className="rounded-xl border border-dashed border-zinc-300 px-4 py-8 text-center text-sm text-zinc-500 dark:border-zinc-700">
                  No testimonials yet. Add one above for submission evidence.
                </div>
              ) : (
                <div className="space-y-3">
                  {evidence.feedback_recent.map((item) => (
                    <blockquote
                      key={item.id}
                      className="rounded-xl border border-zinc-200 bg-white px-4 py-3 dark:border-zinc-800 dark:bg-zinc-950"
                    >
                      <p className="text-sm leading-6 text-zinc-700 dark:text-zinc-300">
                        &ldquo;{item.content}&rdquo;
                      </p>
                      <footer className="mt-2 text-xs text-zinc-500">
                        — {item.author_name} ·{" "}
                        {new Date(item.created_at).toLocaleDateString()}
                      </footer>
                    </blockquote>
                  ))}
                </div>
              )}
            </section>
          </>
        ) : null}
      </div>
    </div>
  );
}
