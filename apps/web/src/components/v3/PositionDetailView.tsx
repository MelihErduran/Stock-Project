"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { fetchV3PositionDetail, fetchV3PositionHistory } from "@/lib/api";
import type {
  V3FusionJson,
  V3PositionDetail,
  V3PositionEvaluation,
  V3PositionHistoryPoint,
} from "@/types/v3";

import { BiasHistoryChart } from "./BiasHistoryChart";
import { ComplianceDisclaimer } from "./ComplianceDisclaimer";
import {
  biasLabel,
  biasStyle,
  flagLabel,
  formatFusionScore,
  formatMoney,
  formatPct,
  pnlColor,
} from "./format";

function factors(list: string[] | undefined, tone: "pos" | "neg") {
  if (!list || list.length === 0) return null;
  return (
    <ul className="mt-2 space-y-1">
      {list.slice(0, 3).map((item) => (
        <li
          key={item}
          className={`text-xs leading-5 ${
            tone === "pos" ? "text-emerald-700 dark:text-emerald-300" : "text-red-600 dark:text-red-300"
          }`}
        >
          {tone === "pos" ? "+ " : "− "}
          {item}
        </li>
      ))}
    </ul>
  );
}

function HorizonBlock({
  label,
  bias,
  confidence,
  fusion,
}: {
  label: string;
  bias: string | null;
  confidence: string | null;
  fusion: V3FusionJson | null;
}) {
  const conf = confidence ? Math.round(Number(confidence) * 100) : null;
  const scoreLabel = formatFusionScore(fusion?.final_score);
  return (
    <div className="rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950">
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
          {label}
        </p>
        <span className={`rounded-md px-2 py-0.5 text-xs font-medium ${biasStyle(bias)}`}>
          {biasLabel(bias)}
          {scoreLabel ? ` · ${scoreLabel}` : ""}
          {conf !== null ? ` · ${conf}%` : ""}
        </span>
      </div>
      <p className="mt-3 text-sm leading-6 text-zinc-700 dark:text-zinc-300">
        {fusion?.explanation || "No explanation available for this horizon."}
      </p>
      {factors(fusion?.positive_factors, "pos")}
      {factors(fusion?.negative_factors, "neg")}
    </div>
  );
}

function Section({
  title,
  children,
  banner,
}: {
  title: string;
  children: React.ReactNode;
  banner?: React.ReactNode;
}) {
  return (
    <section className="space-y-3">
      <h2 className="text-base font-semibold text-zinc-950 dark:text-zinc-50">
        {title}
      </h2>
      {banner}
      {children}
    </section>
  );
}

function ChangedSection({ evaluation }: { evaluation: V3PositionEvaluation }) {
  const changes = [
    evaluation.bias_change_1d ? `1D: ${evaluation.bias_change_1d}` : null,
    evaluation.bias_change_5d ? `5D: ${evaluation.bias_change_5d}` : null,
    evaluation.bias_change_20d ? `20D: ${evaluation.bias_change_20d}` : null,
  ].filter((v): v is string => v !== null);
  const flags = evaluation.new_risk_flags ?? [];
  const hasChange =
    changes.length > 0 ||
    flags.length > 0 ||
    Boolean(evaluation.driver_change);

  return (
    <Section title="What changed since yesterday">
      {!hasChange ? (
        <p className="rounded-xl border border-dashed border-zinc-300 px-4 py-6 text-sm text-zinc-500 dark:border-zinc-700">
          No significant change since yesterday.
        </p>
      ) : (
        <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-4 dark:border-indigo-900 dark:bg-indigo-950">
          {evaluation.card_summary ? (
            <p className="text-sm font-medium text-indigo-950 dark:text-indigo-100">
              {evaluation.card_summary}
            </p>
          ) : null}
          {changes.length > 0 ? (
            <div className="mt-3 flex flex-wrap gap-1.5">
              {changes.map((c) => (
                <span
                  key={c}
                  className="rounded-md bg-white px-2 py-0.5 text-xs font-medium text-indigo-800 dark:bg-indigo-900 dark:text-indigo-200"
                >
                  Δ {c}
                </span>
              ))}
            </div>
          ) : null}
          {evaluation.driver_change ? (
            <p className="mt-2 text-xs text-indigo-800 dark:text-indigo-300">
              Driver: {evaluation.driver_change}
            </p>
          ) : null}
          {flags.length > 0 ? (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {flags.map((f) => (
                <span
                  key={f}
                  className="rounded-full border border-amber-300 bg-amber-100 px-2 py-0.5 text-[10px] font-medium text-amber-900 dark:border-amber-700 dark:bg-amber-900 dark:text-amber-100"
                >
                  new: {flagLabel(f)}
                </span>
              ))}
            </div>
          ) : null}
        </div>
      )}
    </Section>
  );
}

type Props = { positionId: string };

export function PositionDetailView({ positionId }: Props) {
  const [detail, setDetail] = useState<V3PositionDetail | null>(null);
  const [history, setHistory] = useState<V3PositionHistoryPoint[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const timer = setTimeout(async () => {
      try {
        const [d, h] = await Promise.all([
          fetchV3PositionDetail(positionId),
          fetchV3PositionHistory(positionId, 30),
        ]);
        if (!cancelled) {
          setDetail(d);
          setHistory(h.items);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load position");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }, 0);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [positionId]);

  if (loading) {
    return (
      <p className="text-sm text-zinc-500">Loading position detail…</p>
    );
  }
  if (error || !detail) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-6 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
        {error ?? "Position not found"}
        <div className="mt-3">
          <Link href="/v3/dashboard" className="underline">
            Back to dashboard
          </Link>
        </div>
      </div>
    );
  }

  const evaluation = detail.latest_evaluation;
  const news = evaluation?.news_json;
  const macro = evaluation?.macro_json;
  const fundamentals = evaluation?.fundamentals_json;
  const risk = evaluation?.risk_json;
  const eventRisk = macro?.regime_label === "event_risk_high";

  return (
    <div className="space-y-8">
      <div>
        <Link
          href="/v3/dashboard"
          className="text-xs font-medium text-zinc-500 underline"
        >
          ← Dashboard
        </Link>
        <div className="mt-2 flex flex-wrap items-baseline justify-between gap-3">
          <div>
            <h2 className="text-2xl font-semibold text-zinc-950 dark:text-zinc-50">
              {detail.symbol}
            </h2>
            <p className="text-sm text-zinc-500">
              {detail.portfolio_name} · {Number(detail.shares).toLocaleString()}{" "}
              shares · basis {formatMoney(detail.cost_basis_per_share)}
              {detail.acquired_date ? ` · acquired ${detail.acquired_date}` : ""}
            </p>
          </div>
          {evaluation ? (
            <div className="text-right">
              <p className="text-lg font-semibold text-zinc-900 dark:text-zinc-100">
                {formatMoney(evaluation.current_price)}{" "}
                <span className={`text-sm ${pnlColor(evaluation.day_change_pct)}`}>
                  {formatPct(evaluation.day_change_pct)}
                </span>
              </p>
              <p className={`text-sm ${pnlColor(evaluation.unrealized_pnl_pct)}`}>
                {formatPct(evaluation.unrealized_pnl_pct)} unrealized
              </p>
            </div>
          ) : null}
        </div>
        <div className="mt-2 flex gap-3 text-xs">
          <Link
            href={`/v3/portfolios/${detail.portfolio_id}/settings`}
            className="text-zinc-500 underline"
          >
            Settings
          </Link>
          <Link
            href={`/v3/portfolios/${detail.portfolio_id}/history`}
            className="text-zinc-500 underline"
          >
            Snapshot history
          </Link>
        </div>
      </div>

      {!evaluation ? (
        <p className="rounded-xl border border-dashed border-zinc-300 px-4 py-8 text-center text-sm text-zinc-500 dark:border-zinc-700">
          No completed evaluation yet. Refresh the portfolio from the dashboard.
        </p>
      ) : (
        <>
          <ChangedSection evaluation={evaluation} />

          <Section title="Directional bias">
            <div className="grid gap-4 lg:grid-cols-3">
              <HorizonBlock
                label="1 day"
                bias={evaluation.bias_1d}
                confidence={evaluation.confidence_1d}
                fusion={evaluation.fusion_1d_json}
              />
              <HorizonBlock
                label="5 day"
                bias={evaluation.bias_5d}
                confidence={evaluation.confidence_5d}
                fusion={evaluation.fusion_5d_json}
              />
              <HorizonBlock
                label="20 day"
                bias={evaluation.bias_20d}
                confidence={evaluation.confidence_20d}
                fusion={evaluation.fusion_20d_json}
              />
            </div>
          </Section>

          <Section title="News">
            <div className="rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950">
              <p className="text-sm leading-6 text-zinc-700 dark:text-zinc-300">
                {(news?.summary as string | undefined) ||
                  "No news summary for this evaluation."}
              </p>
              {news?.sources && news.sources.length > 0 ? (
                <ul className="mt-3 space-y-1.5 border-t border-zinc-100 pt-3 dark:border-zinc-900">
                  {news.sources.map((source, i) => (
                    <li key={`${source.title}-${i}`} className="text-xs text-zinc-500">
                      {source.url ? (
                        <a
                          href={source.url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-indigo-600 underline dark:text-indigo-400"
                        >
                          {source.title}
                        </a>
                      ) : (
                        source.title
                      )}
                      {source.published_at
                        ? ` · ${String(source.published_at).slice(0, 10)}`
                        : ""}
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>
          </Section>

          <Section
            title="Macro / Fed"
            banner={
              eventRisk ? (
                <div className="rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-sm font-medium text-red-800 dark:border-red-800 dark:bg-red-950 dark:text-red-200">
                  Event risk high — macro calendar flags elevated near-term risk.
                </div>
              ) : null
            }
          >
            <div className="rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950">
              <p className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                Regime: {(macro?.regime_label as string | undefined) || "—"}
              </p>
              <p className="mt-2 text-sm leading-6 text-zinc-700 dark:text-zinc-300">
                {(macro?.summary as string | undefined) ||
                  "No macro note for this evaluation."}
              </p>
              {Array.isArray(macro?.upcoming_events) &&
              macro.upcoming_events.length > 0 ? (
                <ul className="mt-3 space-y-1 border-t border-zinc-100 pt-3 text-xs text-zinc-500 dark:border-zinc-900">
                  {macro.upcoming_events.slice(0, 5).map((event, i) => (
                    <li key={i}>
                      {event.date ? `${event.date} · ` : ""}
                      {event.name || event.event_type || "Event"}
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>
          </Section>

          <Section
            title="Fundamentals"
            banner={
              fundamentals?.earnings_date ? (
                <EarningsBanner earningsDate={String(fundamentals.earnings_date)} />
              ) : null
            }
          >
            <div className="rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950">
              <p className="text-xs text-zinc-500">
                Quality:{" "}
                <span className="font-medium text-zinc-800 dark:text-zinc-200">
                  {(fundamentals?.quality_label as string | undefined) || "—"}
                </span>
                {typeof fundamentals?.score === "number"
                  ? ` · score ${fundamentals.score}`
                  : ""}
                {fundamentals?.earnings_date
                  ? ` · earnings ${String(fundamentals.earnings_date).slice(0, 10)}`
                  : ""}
              </p>
              <p className="mt-2 text-sm leading-6 text-zinc-700 dark:text-zinc-300">
                {(fundamentals?.summary as string | undefined) ||
                  "No fundamentals summary for this evaluation."}
              </p>
            </div>
          </Section>

          <Section title="Risk">
            <div className="rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950">
              <p className="text-sm leading-6 text-zinc-700 dark:text-zinc-300">
                {(risk?.risk_note as string | undefined) ||
                  "No active risk note."}
              </p>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {[
                  ...(risk?.risk_flags ?? []),
                  ...(risk?.risk_factors ?? []),
                ]
                  .filter((v, i, arr) => arr.indexOf(v) === i)
                  .map((flag) => (
                    <span
                      key={flag}
                      className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-800 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-300"
                    >
                      {flagLabel(flag)}
                    </span>
                  ))}
              </div>
            </div>
          </Section>

          <Section title="What to watch">
            {(evaluation.what_to_watch?.length ?? 0) > 0 ? (
              <ul className="space-y-2 rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950">
                {evaluation.what_to_watch!.map((item) => (
                  <li
                    key={item}
                    className="text-sm leading-6 text-zinc-700 dark:text-zinc-300"
                  >
                    · {item}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-zinc-500">Nothing flagged to watch.</p>
            )}
          </Section>

          <Section title="History · 5d bias (30 days)">
            <div className="rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950">
              <BiasHistoryChart items={history} />
            </div>
          </Section>

          <ComplianceDisclaimer className="text-left text-xs leading-5 text-zinc-500" />
        </>
      )}
    </div>
  );
}

function EarningsBanner({ earningsDate }: { earningsDate: string }) {
  const date = new Date(`${earningsDate.slice(0, 10)}T00:00:00Z`);
  const now = new Date();
  const hours = (date.getTime() - now.getTime()) / (1000 * 60 * 60);
  if (hours < 0 || hours > 48) return null;
  return (
    <div className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-sm font-medium text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200">
      Earnings within 48 hours ({earningsDate.slice(0, 10)}).
    </div>
  );
}
