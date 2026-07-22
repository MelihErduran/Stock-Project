import type { V3MetricsPositionRow, V3PositionEvaluation } from "@/types/v3";

import { ComplianceDisclaimer } from "./ComplianceDisclaimer";
import {
  biasLabel,
  biasStyle,
  flagLabel,
  formatFusionScore,
  formatMoney,
  formatPct,
  formatSignedMoney,
  pnlColor,
} from "./format";

function ConfidenceBar({ value }: { value: string | null }) {
  const pct = value ? Math.round(Number(value) * 100) : 0;
  return (
    <div className="mt-1 h-1 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
      <div
        className="h-full rounded-full bg-zinc-400 dark:bg-zinc-500"
        style={{ width: `${Math.min(100, Math.max(0, pct))}%` }}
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
      <p className="text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
        {horizon}
      </p>
      <span
        className={`mt-0.5 inline-block max-w-full truncate rounded-md px-1.5 py-0.5 text-[11px] font-medium ${biasStyle(bias)}`}
      >
        {biasLabel(bias)}
      </span>
      {scoreLabel ? (
        <p className="mt-0.5 text-[10px] tabular-nums text-zinc-400">{scoreLabel}</p>
      ) : null}
      <ConfidenceBar value={confidence} />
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
};

export function PositionCard({ evaluation, metricsRow }: Props) {
  const attention = evaluation.attention_score ?? 0;
  const biasChanges = [
    evaluation.bias_change_1d ? `1D: ${evaluation.bias_change_1d}` : null,
    evaluation.bias_change_5d ? `5D: ${evaluation.bias_change_5d}` : null,
    evaluation.bias_change_20d ? `20D: ${evaluation.bias_change_20d}` : null,
  ].filter((v): v is string => v !== null);
  const flags = riskFlags(evaluation);

  if (evaluation.status === "failed") {
    return (
      <article className="rounded-xl border border-red-200 bg-red-50 p-4 dark:border-red-900 dark:bg-red-950">
        <p className="font-semibold text-zinc-950 dark:text-zinc-50">
          {evaluation.symbol}
        </p>
        <p className="mt-1 text-xs text-red-600 dark:text-red-300">
          Evaluation failed{evaluation.error ? `: ${evaluation.error}` : "."}
        </p>
      </article>
    );
  }

  return (
    <article className="relative rounded-xl border border-zinc-200 bg-white p-4 shadow-sm transition hover:border-zinc-300 dark:border-zinc-800 dark:bg-zinc-950 dark:hover:border-zinc-700">
      {attention >= 5 ? (
        <span
          className="absolute top-3 right-3 rounded-full bg-red-100 px-2 py-0.5 text-[10px] font-bold text-red-700 dark:bg-red-900 dark:text-red-200"
          title={`Attention score ${attention}`}
        >
          ⚠ {attention}
        </span>
      ) : null}

      <div className="flex items-baseline justify-between gap-2 pr-12">
        <p className="text-base font-semibold text-zinc-950 dark:text-zinc-50">
          {evaluation.symbol}
        </p>
        <p className="text-sm text-zinc-900 dark:text-zinc-100">
          {formatMoney(evaluation.current_price)}{" "}
          <span className={`text-xs ${pnlColor(evaluation.day_change_pct)}`}>
            {formatPct(evaluation.day_change_pct)}
          </span>
        </p>
      </div>

      {metricsRow ? (
        <p className="mt-1 text-xs text-zinc-500">
          {metricsRow.shares.toLocaleString()} sh · {formatMoney(metricsRow.value)}{" "}
          · {metricsRow.weight_pct.toFixed(1)}% of portfolio
        </p>
      ) : null}

      <p className="mt-1 text-xs">
        <span className={pnlColor(metricsRow?.unrealized_pnl ?? evaluation.unrealized_pnl_pct)}>
          {metricsRow ? `${formatSignedMoney(metricsRow.unrealized_pnl)} ` : ""}
          ({formatPct(evaluation.unrealized_pnl_pct)})
        </span>{" "}
        <span className="text-zinc-400">
          unrealized
          {metricsRow ? ` · basis ${formatMoney(metricsRow.cost_basis)}` : ""}
        </span>
      </p>

      <div className="mt-3 flex gap-2">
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
            <span
              key={change}
              className="rounded-md bg-indigo-50 px-1.5 py-0.5 text-[10px] font-medium text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
            >
              Δ {change}
            </span>
          ))}
        </div>
      ) : null}

      {evaluation.card_summary ? (
        <p className="mt-2 text-xs leading-5 text-zinc-600 dark:text-zinc-400">
          {evaluation.card_summary}
        </p>
      ) : null}

      {flags.length > 0 ? (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {flags.map((flag) => (
            <span
              key={flag}
              className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-800 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-300"
            >
              {flagLabel(flag)}
            </span>
          ))}
        </div>
      ) : null}

      <ComplianceDisclaimer className="mt-3 border-t border-zinc-100 pt-2 text-left text-[10px] leading-4 text-zinc-400 dark:border-zinc-900" />
    </article>
  );
}
