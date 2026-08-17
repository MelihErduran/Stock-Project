"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import {
  Alert,
  Badge,
  ButtonLink,
  Card,
  Eyebrow,
  Skeleton,
  cn,
} from "@/components/ui";
import { fetchPositionLots, fetchV3PositionDetail, fetchV3PositionHistory } from "@/lib/api";
import type {
  BrokerLot,
  V3FusionJson,
  V3PositionDetail,
  V3PositionEvaluation,
  V3PositionHistoryPoint,
} from "@/types/v3";

import { BiasHistoryChart } from "./BiasHistoryChart";
import {
  biasDirection,
  biasLabel,
  biasStyle,
  flagLabel,
  formatFusionScore,
  formatMoney,
  formatPct,
  humanizeBiasChange,
  pnlColor,
} from "./format";

function FactorList({
  list,
  tone,
}: {
  list: string[] | undefined;
  tone: "pos" | "neg";
}) {
  if (!list || list.length === 0) return null;
  return (
    <ul className="mt-2.5 space-y-1.5">
      {list.slice(0, 3).map((item) => (
        <li
          key={item}
          className={cn(
            "flex gap-2 text-xs leading-5",
            tone === "pos" ? "text-bull" : "text-bear",
          )}
        >
          <span aria-hidden="true" className="font-mono">
            {tone === "pos" ? "+" : "−"}
          </span>
          <span className="text-muted">{item}</span>
        </li>
      ))}
    </ul>
  );
}

const DIRECTION_BAR: Record<string, string> = {
  bull: "bg-bull",
  bear: "bg-bear",
  warn: "bg-warn",
  flat: "bg-subtle",
};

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
    <Card className="flex h-full flex-col">
      <div className="flex items-center justify-between gap-2">
        <Eyebrow>{label}</Eyebrow>
        {scoreLabel ? (
          <span className="font-mono text-xs text-subtle tnum">
            {scoreLabel}
          </span>
        ) : null}
      </div>

      <span
        className={cn(
          "mt-2.5 inline-flex w-fit rounded-md px-2 py-0.5 text-xs font-medium capitalize",
          biasStyle(bias),
        )}
      >
        {biasLabel(bias)}
      </span>

      {conf !== null ? (
        <div className="mt-3">
          <div className="flex items-center justify-between text-[10px] text-subtle">
            <span>confidence</span>
            <span className="font-mono tnum">{conf}%</span>
          </div>
          <div className="mt-1 h-1 overflow-hidden rounded-full bg-surface-3">
            <div
              className={cn(
                "h-full rounded-full",
                DIRECTION_BAR[biasDirection(bias)],
              )}
              style={{ width: `${Math.min(100, Math.max(0, conf))}%` }}
            />
          </div>
        </div>
      ) : null}

      <p className="mt-3.5 text-sm leading-6 text-muted">
        {fusion?.explanation || "No explanation available for this horizon."}
      </p>
      <FactorList list={fusion?.positive_factors} tone="pos" />
      <FactorList list={fusion?.negative_factors} tone="neg" />
    </Card>
  );
}

function Section({
  title,
  children,
  banner,
  action,
}: {
  title: string;
  children: React.ReactNode;
  banner?: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold tracking-tight text-foreground">
          {title}
        </h2>
        {action}
      </div>
      {banner}
      {children}
    </section>
  );
}

function ChangedSection({ evaluation }: { evaluation: V3PositionEvaluation }) {
  const changes = [
    evaluation.bias_change_1d
      ? `1D ${humanizeBiasChange(evaluation.bias_change_1d)}`
      : null,
    evaluation.bias_change_5d
      ? `5D ${humanizeBiasChange(evaluation.bias_change_5d)}`
      : null,
    evaluation.bias_change_20d
      ? `20D ${humanizeBiasChange(evaluation.bias_change_20d)}`
      : null,
  ].filter((v): v is string => v !== null);
  const flags = evaluation.new_risk_flags ?? [];
  const hasChange =
    changes.length > 0 || flags.length > 0 || Boolean(evaluation.driver_change);

  return (
    <Section title="What changed since yesterday">
      {!hasChange ? (
        <Card className="border-dashed">
          <p className="text-sm text-muted">
            No significant change since yesterday.
          </p>
        </Card>
      ) : (
        <Card className="border-brand/30 bg-brand-soft/40">
          {evaluation.card_summary ? (
            <p className="text-sm font-medium leading-6 text-foreground">
              {evaluation.card_summary}
            </p>
          ) : null}
          {changes.length > 0 ? (
            <div className="mt-3 flex flex-wrap gap-1.5">
              {changes.map((c) => (
                <Badge key={c} tone="brand">
                  Δ {c}
                </Badge>
              ))}
            </div>
          ) : null}
          {evaluation.driver_change ? (
            <p className="mt-3 text-xs leading-5 text-muted">
              <span className="font-medium text-foreground">Driver:</span>{" "}
              {evaluation.driver_change}
            </p>
          ) : null}
          {flags.length > 0 ? (
            <div className="mt-3 flex flex-wrap gap-1.5">
              {flags.map((f) => (
                <Badge key={f} tone="warn">
                  new · {flagLabel(f)}
                </Badge>
              ))}
            </div>
          ) : null}
        </Card>
      )}
    </Section>
  );
}

type Props = { positionId: string };

export function PositionDetailView({ positionId }: Props) {
  const [detail, setDetail] = useState<V3PositionDetail | null>(null);
  const [history, setHistory] = useState<V3PositionHistoryPoint[]>([]);
  const [lots, setLots] = useState<BrokerLot[]>([]);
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
        let lotRows: BrokerLot[] = [];
        try {
          lotRows = await fetchPositionLots(d.portfolio_id, d.position_id);
        } catch {
          lotRows = [];
        }
        if (!cancelled) {
          setDetail(d);
          setHistory(h.items);
          setLots(lotRows);
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Failed to load position",
          );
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
      <div className="space-y-6">
        <Skeleton className="h-20 w-full max-w-md rounded-xl" />
        <div className="grid gap-4 lg:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-52 rounded-2xl" />
          ))}
        </div>
        <Skeleton className="h-40 w-full rounded-2xl" />
      </div>
    );
  }

  if (error || !detail) {
    return (
      <Alert
        tone="error"
        title="Position unavailable"
        action={
          <ButtonLink href="/v3/dashboard" variant="outline" size="sm">
            Back to dashboard
          </ButtonLink>
        }
      >
        {error ?? "Position not found"}
      </Alert>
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
      {/* ------------------------------------------------------------ header */}
      <div>
        <Link
          href="/v3/dashboard"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-muted transition-colors hover:text-foreground"
        >
          <span aria-hidden="true">←</span> Dashboard
        </Link>

        <Card className="mt-3" padded={false}>
          <div className="flex flex-wrap items-start justify-between gap-4 p-5">
            <div className="min-w-0">
              <h2 className="font-mono text-2xl font-semibold tracking-tight text-foreground">
                {detail.symbol}
              </h2>
              <p className="mt-1 text-xs leading-5 text-subtle">
                {detail.portfolio_name} ·{" "}
                <span className="font-mono tnum">
                  {Number(detail.shares).toLocaleString()}
                </span>{" "}
                shares · basis{" "}
                <span className="font-mono tnum">
                  {formatMoney(detail.cost_basis_per_share)}
                </span>
                {detail.acquired_date ? ` · acquired ${detail.acquired_date}` : ""}
              </p>
            </div>
            {evaluation ? (
              <div className="text-right">
                <p className="font-mono text-xl font-semibold text-foreground tnum">
                  {formatMoney(evaluation.current_price)}
                </p>
                <p
                  className={cn(
                    "font-mono text-sm tnum",
                    pnlColor(evaluation.day_change_pct),
                  )}
                >
                  {formatPct(evaluation.day_change_pct)} today
                </p>
                <p
                  className={cn(
                    "font-mono text-xs tnum",
                    pnlColor(evaluation.unrealized_pnl_pct),
                  )}
                >
                  {formatPct(evaluation.unrealized_pnl_pct)} unrealized
                </p>
              </div>
            ) : null}
          </div>
          <div className="flex flex-wrap gap-1 border-t border-line px-3 py-2">
            <ButtonLink
              href={`/v3/portfolios/${detail.portfolio_id}/settings`}
              variant="ghost"
              size="sm"
            >
              Portfolio settings
            </ButtonLink>
            <ButtonLink
              href={`/v3/portfolios/${detail.portfolio_id}/history`}
              variant="ghost"
              size="sm"
            >
              Snapshot history
            </ButtonLink>
          </div>
        </Card>
      </div>

      {lots.length > 0 ? (
        <Card as="section">
          <Eyebrow>Purchase history</Eyebrow>
          <h3 className="mt-1 text-base font-semibold text-foreground">
            Buys synced from Robinhood
          </h3>
          <div className="mt-4 overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead>
                <tr className="border-b border-line text-[10px] font-semibold uppercase tracking-[0.14em] text-subtle">
                  <th className="py-2 pr-4">Date</th>
                  <th className="py-2 pr-4">Shares</th>
                  <th className="py-2">Price paid</th>
                </tr>
              </thead>
              <tbody>
                {lots.map((lot) => (
                  <tr key={lot.id} className="border-b border-line/70">
                    <td className="py-2.5 pr-4 font-mono text-xs tnum">
                      {lot.trade_date}
                    </td>
                    <td className="py-2.5 pr-4 font-mono text-xs tnum">
                      {Number(lot.units).toLocaleString()}
                    </td>
                    <td className="py-2.5 font-mono text-xs tnum">
                      {formatMoney(lot.price)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : null}

      {!evaluation ? (
        <Card className="border-dashed py-10 text-center">
          <p className="text-sm text-muted">
            No completed evaluation yet. Refresh the portfolio from the
            dashboard.
          </p>
        </Card>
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
            <Card>
              <p className="text-sm leading-6 text-muted">
                {(news?.summary as string | undefined) ||
                  "No news summary for this evaluation."}
              </p>
              {news?.sources && news.sources.length > 0 ? (
                <ul className="mt-4 space-y-2 border-t border-line pt-3.5">
                  {news.sources.map((source, i) => (
                    <li
                      key={`${source.title}-${i}`}
                      className="text-xs leading-5 text-subtle"
                    >
                      {source.url ? (
                        <a
                          href={source.url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-brand underline decoration-brand/30 underline-offset-2 hover:decoration-brand"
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
            </Card>
          </Section>

          <Section
            title="Macro / Fed"
            banner={
              eventRisk ? (
                <Alert tone="error" title="Event risk high">
                  The macro calendar flags elevated near-term risk for this
                  name.
                </Alert>
              ) : null
            }
          >
            <Card>
              <Eyebrow>
                Regime · {(macro?.regime_label as string | undefined) || "—"}
              </Eyebrow>
              <p className="mt-2.5 text-sm leading-6 text-muted">
                {(macro?.summary as string | undefined) ||
                  "No macro note for this evaluation."}
              </p>
              {Array.isArray(macro?.upcoming_events) &&
              macro.upcoming_events.length > 0 ? (
                <ul className="mt-4 space-y-1.5 border-t border-line pt-3.5 text-xs text-subtle">
                  {macro.upcoming_events.slice(0, 5).map((event, i) => (
                    <li key={i} className="flex gap-2">
                      {event.date ? (
                        <span className="font-mono tnum text-muted">
                          {event.date}
                        </span>
                      ) : null}
                      <span>{event.name || event.event_type || "Event"}</span>
                    </li>
                  ))}
                </ul>
              ) : null}
            </Card>
          </Section>

          <Section
            title="Fundamentals"
            banner={
              fundamentals?.earnings_date ? (
                <EarningsBanner
                  earningsDate={String(fundamentals.earnings_date)}
                />
              ) : null
            }
          >
            <Card>
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone="neutral" className="capitalize">
                  {(fundamentals?.quality_label as string | undefined) ||
                    "quality —"}
                </Badge>
                {typeof fundamentals?.score === "number" ? (
                  <span className="font-mono text-xs text-subtle tnum">
                    score {fundamentals.score}
                  </span>
                ) : null}
                {fundamentals?.earnings_date ? (
                  <span className="font-mono text-xs text-subtle tnum">
                    earnings {String(fundamentals.earnings_date).slice(0, 10)}
                  </span>
                ) : null}
              </div>
              <p className="mt-3 text-sm leading-6 text-muted">
                {(fundamentals?.summary as string | undefined) ||
                  "No fundamentals summary for this evaluation."}
              </p>
            </Card>
          </Section>

          <Section title="Risk">
            <Card>
              <p className="text-sm leading-6 text-muted">
                {(risk?.risk_note as string | undefined) || "No active risk note."}
              </p>
              {[...(risk?.risk_flags ?? []), ...(risk?.risk_factors ?? [])]
                .filter((v, i, arr) => arr.indexOf(v) === i)
                .length > 0 ? (
                <div className="mt-3.5 flex flex-wrap gap-1.5">
                  {[...(risk?.risk_flags ?? []), ...(risk?.risk_factors ?? [])]
                    .filter((v, i, arr) => arr.indexOf(v) === i)
                    .map((flag) => (
                      <Badge key={flag} tone="warn">
                        {flagLabel(flag)}
                      </Badge>
                    ))}
                </div>
              ) : null}
            </Card>
          </Section>

          <Section title="What to watch">
            {(evaluation.what_to_watch?.length ?? 0) > 0 ? (
              <Card>
                <ul className="space-y-2.5">
                  {evaluation.what_to_watch!.map((item) => (
                    <li
                      key={item}
                      className="flex gap-2.5 text-sm leading-6 text-muted"
                    >
                      <span
                        aria-hidden="true"
                        className="mt-2 size-1.5 shrink-0 rounded-full bg-brand"
                      />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </Card>
            ) : (
              <Card className="border-dashed">
                <p className="text-sm text-muted">Nothing flagged to watch.</p>
              </Card>
            )}
          </Section>

          <Section title="5d bias trajectory · 30 days">
            <Card>
              <BiasHistoryChart items={history} />
            </Card>
          </Section>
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
    <Alert tone="warn" title="Earnings within 48 hours">
      Reporting on {earningsDate.slice(0, 10)}.
    </Alert>
  );
}
