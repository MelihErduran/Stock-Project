import { Badge, Card, cn } from "@/components/ui";
import type { V3MetricsPositionRow, V3PositionEvaluation } from "@/types/v3";

import {
  biasDirection,
  biasLabel,
  biasStyle,
  flagLabel,
  formatFusionScore,
  formatMoney,
  formatPct,
  formatSignedMoney,
  humanizeBiasChange,
  pnlColor,
} from "./format";

const DIRECTION_BAR: Record<string, string> = {
  bull: "bg-bull",
  bear: "bg-bear",
  warn: "bg-warn",
  flat: "bg-subtle",
};

function ConfidenceBar({
  value,
  bias,
}: {
  value: string | null;
  bias: string | null;
}) {
  const pct = value ? Math.round(Number(value) * 100) : 0;
  const clamped = Math.min(100, Math.max(0, pct));
  return (
    <div
      className="mt-1.5 h-1 w-full overflow-hidden rounded-full bg-surface-3"
      title={value ? `Confidence ${clamped}%` : "No confidence reported"}
    >
      <div
        className={cn(
          "h-full rounded-full transition-[width] duration-500",
          DIRECTION_BAR[biasDirection(bias)],
        )}
        style={{ width: `${clamped}%` }}
      />
    </div>
  );
}

function BiasPill({
  horizon,
  bias,
  confidence,
  score,
}: {
  horizon: string;
  bias: string | null;
  confidence: string | null;
  score?: number | null;
}) {
  const scoreLabel = formatFusionScore(score);
  return (
    <div className="min-w-0 flex-1">
      <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-subtle">
        {horizon}
      </p>
      <span
        className={cn(
          "mt-1 inline-block max-w-full truncate rounded-md px-1.5 py-0.5 text-[11px] font-medium capitalize",
          biasStyle(bias),
        )}
      >
        {biasLabel(bias)}
      </span>
      {scoreLabel ? (
        <p className="mt-1 font-mono text-[10px] text-subtle tnum">
          {scoreLabel}
        </p>
      ) : null}
      <ConfidenceBar value={confidence} bias={bias} />
    </div>
  );
}

function riskFlags(evaluation: V3PositionEvaluation): string[] {
  const flags = new Set<string>();
  for (const f of evaluation.new_risk_flags ?? []) flags.add(f);
  for (const f of evaluation.risk_json?.risk_flags ?? []) flags.add(f);
  for (const f of evaluation.risk_json?.risk_factors ?? []) flags.add(f);
  return Array.from(flags).slice(0, 3);
}

type Props = {
  evaluation: V3PositionEvaluation;
  metricsRow: V3MetricsPositionRow | undefined;
  /** Set when the card is wrapped in a link so it can lift on hover. */
  interactive?: boolean;
};

export function PositionCard({
  evaluation,
  metricsRow,
  interactive = false,
}: Props) {
  const attention = evaluation.attention_score ?? 0;
  const biasChanges = [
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
  const flags = riskFlags(evaluation);

  if (evaluation.status === "failed") {
    return (
      <Card
        as="article"
        className="h-full border-bear-line bg-bear-soft"
        padded={false}
      >
        <div className="p-4">
          <p className="font-mono text-sm font-semibold text-foreground">
            {evaluation.symbol}
          </p>
          <p className="mt-1 text-xs leading-5 text-bear">
            Evaluation failed{evaluation.error ? `: ${evaluation.error}` : "."}
          </p>
        </div>
      </Card>
    );
  }

  return (
    <Card
      as="article"
      interactive={interactive}
      padded={false}
      className="group flex h-full flex-col p-4"
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <p className="font-mono text-sm font-semibold tracking-tight text-foreground">
            {evaluation.symbol}
          </p>
          {attention >= 5 ? (
            <Badge tone="warn" title={`Attention score ${attention}`}>
              attn {attention}
            </Badge>
          ) : null}
        </div>
        <div className="text-right">
          <p className="font-mono text-sm text-foreground tnum">
            {formatMoney(evaluation.current_price)}
          </p>
          <p
            className={cn(
              "font-mono text-xs tnum",
              pnlColor(evaluation.day_change_pct),
            )}
          >
            {formatPct(evaluation.day_change_pct)}
          </p>
        </div>
      </div>

      {metricsRow ? (
        <p className="mt-2 font-mono text-[11px] text-subtle tnum">
          {metricsRow.shares.toLocaleString()} sh ·{" "}
          {formatMoney(metricsRow.value)} · {metricsRow.weight_pct.toFixed(1)}%
        </p>
      ) : null}

      <p className="mt-1 text-[11px] leading-5">
        <span
          className={cn(
            "font-mono tnum",
            pnlColor(metricsRow?.unrealized_pnl ?? evaluation.unrealized_pnl_pct),
          )}
        >
          {metricsRow ? `${formatSignedMoney(metricsRow.unrealized_pnl)} ` : ""}(
          {formatPct(evaluation.unrealized_pnl_pct)})
        </span>{" "}
        <span className="text-subtle">
          unrealized
          {metricsRow ? ` · basis ${formatMoney(metricsRow.cost_basis)}` : ""}
        </span>
      </p>

      <div className="mt-4 flex gap-2 border-t border-line pt-3">
        <BiasPill
          horizon="1D"
          bias={evaluation.bias_1d}
          confidence={evaluation.confidence_1d}
          score={evaluation.fusion_1d_json?.final_score}
        />
        <BiasPill
          horizon="5D"
          bias={evaluation.bias_5d}
          confidence={evaluation.confidence_5d}
          score={evaluation.fusion_5d_json?.final_score}
        />
        <BiasPill
          horizon="20D"
          bias={evaluation.bias_20d}
          confidence={evaluation.confidence_20d}
          score={evaluation.fusion_20d_json?.final_score}
        />
      </div>

      {biasChanges.length > 0 ? (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {biasChanges.map((change) => (
            <Badge key={change} tone="info">
              Δ {change}
            </Badge>
          ))}
        </div>
      ) : null}

      {evaluation.card_summary ? (
        <p className="mt-3 text-xs leading-5 text-muted">
          {evaluation.card_summary}
        </p>
      ) : null}

      {flags.length > 0 ? (
        <div className="mt-auto flex flex-wrap gap-1.5 pt-3">
          {flags.map((flag) => (
            <Badge key={flag} tone="warn">
              {flagLabel(flag)}
            </Badge>
          ))}
        </div>
      ) : null}
    </Card>
  );
}
