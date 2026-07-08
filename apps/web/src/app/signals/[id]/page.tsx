import Link from "next/link";
import { notFound } from "next/navigation";

import { fetchSignalDetail } from "@/lib/api";
import { PaperTradeActions } from "@/components/signals/PaperTradeActions";
import type { AgentOutputView, AgentSource, SignalDetail } from "@/types/signals";

type PageProps = {
  params: Promise<{ id: string }>;
};

const VOTE_AGENT_ORDER = [
  "technical_agent",
  "news_agent",
  "macro_agent",
  "fundamentals_agent",
  "risk_agent",
  "fusion_agent",
] as const;

function scoreToVoteLabel(score: number): string {
  if (score >= 70) return "Strong bullish";
  if (score >= 35) return "Cautious bullish";
  if (score <= -70) return "Strong bearish";
  if (score <= -35) return "Cautious bearish";
  return "Neutral";
}

function voteBadgeClass(label: string): string {
  if (label.includes("bullish")) {
    return "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300";
  }
  if (label.includes("bearish")) {
    return "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300";
  }
  return "bg-zinc-100 text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300";
}

function formatAgentName(agentName: string): string {
  return agentName.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function dedupeSources(outputs: AgentOutputView[]): AgentSource[] {
  const seen = new Set<string>();
  const sources: AgentSource[] = [];
  for (const output of outputs) {
    for (const source of output.sources) {
      const key = source.url ?? source.title;
      if (seen.has(key)) continue;
      seen.add(key);
      sources.push(source);
    }
  }
  return sources;
}

function scoreBar(score: number) {
  const width = Math.min(100, Math.abs(score));
  const color =
    score > 0
      ? "bg-emerald-500"
      : score < 0
        ? "bg-red-500"
        : "bg-zinc-400";
  return (
    <div className="h-1.5 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
      <div className={`h-full rounded-full ${color}`} style={{ width: `${width}%` }} />
    </div>
  );
}

function AgentVoteTable({ outputs }: { outputs: AgentOutputView[] }) {
  const rows = VOTE_AGENT_ORDER.map((agentName) =>
    outputs.find((o) => o.agent_name === agentName),
  ).filter((output): output is AgentOutputView => output !== undefined);

  if (rows.length === 0) {
    return (
      <p className="text-sm text-zinc-500">No agent votes available for this signal.</p>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-zinc-200 text-xs uppercase tracking-wide text-zinc-500 dark:border-zinc-800">
            <th className="pb-2 pr-4 font-medium">Agent</th>
            <th className="pb-2 pr-4 font-medium">Vote</th>
            <th className="pb-2 pr-4 font-medium">Score</th>
            <th className="pb-2 pr-4 font-medium">Confidence</th>
            <th className="pb-2 font-medium">Note</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((output) => {
            const vote = scoreToVoteLabel(output.score);
            const noTrade = output.raw_json.no_trade_flag === true;
            const isFusion = output.agent_name === "fusion_agent";
            return (
              <tr
                key={output.agent_name}
                className="border-b border-zinc-100 last:border-0 dark:border-zinc-800"
              >
                <td className="py-2.5 pr-4 font-medium text-zinc-800 dark:text-zinc-200">
                  {formatAgentName(output.agent_name)}
                </td>
                <td className="py-2.5 pr-4">
                  <span
                    className={`rounded-md px-2 py-0.5 text-xs font-medium ${voteBadgeClass(vote)}`}
                  >
                    {vote}
                  </span>
                </td>
                <td className="py-2.5 pr-4 tabular-nums text-zinc-700 dark:text-zinc-300">
                  {output.score}
                </td>
                <td className="py-2.5 pr-4 tabular-nums text-zinc-700 dark:text-zinc-300">
                  {Math.round(output.confidence * 100)}%
                </td>
                <td className="py-2.5 text-xs text-zinc-500">
                  {noTrade ? (
                    <span className="font-medium text-red-600 dark:text-red-400">
                      Watch only
                    </span>
                  ) : isFusion ? (
                    <span>Final blend</span>
                  ) : (
                    "—"
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function RiskWarning({
  signal,
  riskOutput,
}: {
  signal: SignalDetail;
  riskOutput: AgentOutputView | undefined;
}) {
  const isWatchOnly =
    signal.signal_label === "high_risk_no_trade" ||
    signal.recommended_mode === "watch_only";
  const riskNote =
    riskOutput && typeof riskOutput.raw_json.risk_note === "string"
      ? riskOutput.raw_json.risk_note
      : riskOutput?.summary;

  const bannerClass = isWatchOnly
    ? "border-red-300 bg-red-50 text-red-900 dark:border-red-900 dark:bg-red-950 dark:text-red-200"
    : signal.risk_level === "high"
      ? "border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-200"
      : "border-zinc-200 bg-zinc-50 text-zinc-800 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-200";

  const title = isWatchOnly
    ? "High risk — watch only"
    : signal.risk_level === "high"
      ? "Elevated risk warning"
      : "Risk warning";

  const body =
    riskNote ??
    (isWatchOnly
      ? "This signal is blocked from directional trading due to elevated macro, earnings, or volatility risk."
      : `Risk level: ${signal.risk_level}. Mode: ${signal.recommended_mode.replace(/_/g, " ")}.`);

  return (
    <div className={`rounded-lg border px-4 py-3 text-sm ${bannerClass}`}>
      <p className="font-semibold">{title}</p>
      <p className="mt-1 leading-6">{body}</p>
    </div>
  );
}

function UnifiedSources({ sources }: { sources: AgentSource[] }) {
  if (sources.length === 0) {
    return (
      <p className="text-sm text-zinc-500">No external sources linked for this signal.</p>
    );
  }

  return (
    <ul className="space-y-2">
      {sources.map((source, index) => (
        <li key={`${source.url ?? source.title}-${index}`} className="text-sm">
          {source.url ? (
            <a
              href={source.url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-blue-600 underline dark:text-blue-400"
            >
              {source.title}
            </a>
          ) : (
            <span className="text-zinc-700 dark:text-zinc-300">{source.title}</span>
          )}
          {source.published_at ? (
            <span className="ml-2 text-xs text-zinc-500">
              {new Date(source.published_at).toLocaleDateString()}
            </span>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

function SignalOverview({
  signal,
  agentOutputs,
  riskOutput,
}: {
  signal: SignalDetail;
  agentOutputs: AgentOutputView[];
  riskOutput: AgentOutputView | undefined;
}) {
  const unifiedSources = dedupeSources(agentOutputs);

  return (
    <section className="space-y-6 rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
      <div>
        <h2 className="text-sm font-medium uppercase tracking-wide text-zinc-500">
          Agent vote table
        </h2>
        <div className="mt-3">
          <AgentVoteTable outputs={agentOutputs} />
        </div>
      </div>

      <div>
        <h2 className="text-sm font-medium uppercase tracking-wide text-zinc-500">
          Why it fired
        </h2>
        <p className="mt-2 text-sm leading-6 text-zinc-700 dark:text-zinc-300">
          {signal.summary}
        </p>
      </div>

      <div>
        <h2 className="text-sm font-medium uppercase tracking-wide text-zinc-500">
          Risk warning
        </h2>
        <div className="mt-2">
          <RiskWarning signal={signal} riskOutput={riskOutput} />
        </div>
      </div>

      <div>
        <h2 className="text-sm font-medium uppercase tracking-wide text-zinc-500">
          Sources
        </h2>
        <div className="mt-2">
          <UnifiedSources sources={unifiedSources} />
        </div>
      </div>

      <div>
        <h2 className="text-sm font-medium uppercase tracking-wide text-zinc-500">
          Invalidation condition
        </h2>
        <p className="mt-2 text-sm leading-6 text-zinc-700 dark:text-zinc-300">
          {signal.invalidation_condition}
        </p>
      </div>
    </section>
  );
}

function MacroAgentSection({ output }: { output: AgentOutputView }) {
  const regimeLabel =
    typeof output.raw_json.regime_label === "string"
      ? output.raw_json.regime_label
      : "neutral";
  const upcomingEvents = Array.isArray(output.raw_json.upcoming_events)
    ? (output.raw_json.upcoming_events as Array<{
        name?: string;
        event_date?: string;
        event_type?: string;
        impact?: string;
      }>)
    : [];
  const hasRiskWarning =
    regimeLabel === "event_risk_high" || output.risks.length > 0;

  const regimeBadgeClass =
    regimeLabel === "event_risk_high"
      ? "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300"
      : regimeLabel === "risk_off"
        ? "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
        : regimeLabel === "risk_on"
          ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
          : "bg-zinc-100 text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300";

  return (
    <section className="rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
      {hasRiskWarning ? (
        <div
          className={`mb-4 rounded-lg border px-4 py-3 text-sm ${
            regimeLabel === "event_risk_high"
              ? "border-red-300 bg-red-50 text-red-900 dark:border-red-900 dark:bg-red-950 dark:text-red-200"
              : "border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-200"
          }`}
        >
          <p className="font-semibold">Macro risk warning</p>
          {output.risks.length > 0 ? (
            <ul className="mt-2 list-disc space-y-1 pl-5">
              {output.risks.map((flag, index) => (
                <li key={`${flag}-${index}`}>{flag}</li>
              ))}
            </ul>
          ) : (
            <p className="mt-1">
              Elevated macro event risk detected near this signal.
            </p>
          )}
        </div>
      ) : null}

      <div className="mb-4 flex items-center justify-between gap-4">
        <h2 className="text-lg font-semibold text-zinc-950 dark:text-zinc-50">
          Macro / Fed Agent
        </h2>
        <span
          className={`rounded-md px-2 py-0.5 text-xs font-medium ${regimeBadgeClass}`}
        >
          {regimeLabel.replace(/_/g, " ")}
        </span>
      </div>

      <p className="text-sm leading-6 text-zinc-600 dark:text-zinc-400">
        {output.summary}
      </p>

      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <div>
          <div className="mb-1 flex justify-between text-xs text-zinc-500">
            <span>Macro score</span>
            <span>{output.score}</span>
          </div>
          {scoreBar(output.score)}
        </div>
        <div>
          <div className="mb-1 flex justify-between text-xs text-zinc-500">
            <span>Confidence</span>
            <span>{Math.round(output.confidence * 100)}%</span>
          </div>
          {scoreBar(Math.round(output.confidence * 100))}
        </div>
      </div>

      {upcomingEvents.length > 0 ? (
        <div className="mt-5">
          <h3 className="text-xs font-medium uppercase tracking-wide text-zinc-500">
            Upcoming events
          </h3>
          <ul className="mt-2 space-y-2">
            {upcomingEvents.map((event, index) => (
              <li
                key={`${event.name}-${event.event_date}-${index}`}
                className="flex flex-wrap items-center gap-2 text-sm text-zinc-700 dark:text-zinc-300"
              >
                <span className="font-medium">{event.name ?? "Event"}</span>
                {event.event_date ? (
                  <span className="text-xs text-zinc-500">
                    {new Date(event.event_date).toLocaleDateString()}
                  </span>
                ) : null}
                {event.impact ? (
                  <span className="rounded bg-zinc-100 px-1.5 py-0.5 text-xs text-zinc-600 dark:bg-zinc-900 dark:text-zinc-400">
                    {event.impact}
                  </span>
                ) : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {output.sources.length > 0 ? (
        <div className="mt-5">
          <h3 className="text-xs font-medium uppercase tracking-wide text-zinc-500">
            Sources
          </h3>
          <ul className="mt-2 space-y-2">
            {output.sources.map((source, index) => (
              <li key={`${source.title}-${index}`} className="text-sm">
                {source.url ? (
                  <a
                    href={source.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-blue-600 underline dark:text-blue-400"
                  >
                    {source.title}
                  </a>
                ) : (
                  <span className="text-zinc-700 dark:text-zinc-300">
                    {source.title}
                  </span>
                )}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}

function FundamentalsAgentSection({ output }: { output: AgentOutputView }) {
  const qualityLabel =
    typeof output.raw_json.quality_label === "string"
      ? output.raw_json.quality_label
      : "neutral";
  const earningsRiskFlag = output.raw_json.earnings_risk_flag === true;
  const earningsDate =
    typeof output.raw_json.earnings_date === "string"
      ? output.raw_json.earnings_date
      : null;
  const metrics =
    output.raw_json.metrics && typeof output.raw_json.metrics === "object"
      ? (output.raw_json.metrics as Record<string, unknown>)
      : {};
  const hasRiskWarning = earningsRiskFlag || output.risks.length > 0;

  const qualityBadgeClass =
    qualityLabel === "earnings_risk_high"
      ? "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300"
      : qualityLabel === "weak"
        ? "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
        : qualityLabel === "strong"
          ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
          : "bg-zinc-100 text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300";

  const metricRows: Array<{ label: string; key: string; suffix?: string }> = [
    { label: "Revenue growth", key: "revenue_growth_pct", suffix: "%" },
    { label: "EPS growth", key: "eps_growth_pct", suffix: "%" },
    { label: "Operating margin", key: "operating_margin_pct", suffix: "%" },
    { label: "P/E ratio", key: "pe_ratio" },
    { label: "Debt/equity", key: "debt_to_equity" },
  ];

  return (
    <section className="rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
      {hasRiskWarning ? (
        <div className="mb-4 rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-200">
          <p className="font-semibold">Earnings risk warning</p>
          {output.risks.length > 0 ? (
            <ul className="mt-2 list-disc space-y-1 pl-5">
              {output.risks.map((flag, index) => (
                <li key={`${flag}-${index}`}>{flag}</li>
              ))}
            </ul>
          ) : (
            <p className="mt-1">Earnings report is approaching — fundamentals may shift quickly.</p>
          )}
        </div>
      ) : null}

      <div className="mb-4 flex items-center justify-between gap-4">
        <h2 className="text-lg font-semibold text-zinc-950 dark:text-zinc-50">
          Fundamentals Agent
        </h2>
        <span
          className={`rounded-md px-2 py-0.5 text-xs font-medium ${qualityBadgeClass}`}
        >
          {qualityLabel.replace(/_/g, " ")}
        </span>
      </div>

      <p className="text-sm leading-6 text-zinc-600 dark:text-zinc-400">
        {output.summary}
      </p>

      {earningsDate ? (
        <p className="mt-2 text-xs text-zinc-500">
          Next earnings: {new Date(earningsDate).toLocaleDateString()}
        </p>
      ) : null}

      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <div>
          <div className="mb-1 flex justify-between text-xs text-zinc-500">
            <span>Fundamentals score</span>
            <span>{output.score}</span>
          </div>
          {scoreBar(output.score)}
        </div>
        <div>
          <div className="mb-1 flex justify-between text-xs text-zinc-500">
            <span>Confidence</span>
            <span>{Math.round(output.confidence * 100)}%</span>
          </div>
          {scoreBar(Math.round(output.confidence * 100))}
        </div>
      </div>

      {Object.keys(metrics).length > 0 ? (
        <div className="mt-5">
          <h3 className="text-xs font-medium uppercase tracking-wide text-zinc-500">
            Key metrics
          </h3>
          <dl className="mt-2 grid gap-2 sm:grid-cols-2">
            {metricRows.map(({ label, key, suffix }) => {
              const value = metrics[key];
              if (value === null || value === undefined) return null;
              return (
                <div
                  key={key}
                  className="flex justify-between rounded-md bg-zinc-50 px-3 py-2 text-sm dark:bg-zinc-900"
                >
                  <dt className="text-zinc-500">{label}</dt>
                  <dd className="font-medium text-zinc-800 dark:text-zinc-200">
                    {String(value)}
                    {suffix ?? ""}
                  </dd>
                </div>
              );
            })}
            {typeof metrics.as_of_date === "string" ? (
              <div className="flex justify-between rounded-md bg-zinc-50 px-3 py-2 text-sm sm:col-span-2 dark:bg-zinc-900">
                <dt className="text-zinc-500">Data as of</dt>
                <dd className="font-medium text-zinc-800 dark:text-zinc-200">
                  {new Date(metrics.as_of_date).toLocaleDateString()}
                </dd>
              </div>
            ) : null}
          </dl>
        </div>
      ) : null}

      {output.sources.length > 0 ? (
        <div className="mt-5">
          <h3 className="text-xs font-medium uppercase tracking-wide text-zinc-500">
            Sources
          </h3>
          <ul className="mt-2 space-y-2">
            {output.sources.map((source, index) => (
              <li key={`${source.title}-${index}`} className="text-sm">
                {source.url ? (
                  <a
                    href={source.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-blue-600 underline dark:text-blue-400"
                  >
                    {source.title}
                  </a>
                ) : (
                  <span className="text-zinc-700 dark:text-zinc-300">
                    {source.title}
                  </span>
                )}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}

function RiskAgentSection({ output }: { output: AgentOutputView }) {
  const riskPenalty =
    typeof output.raw_json.risk_penalty === "number"
      ? output.raw_json.risk_penalty
      : Math.abs(output.score);
  const confidenceCap =
    typeof output.raw_json.confidence_cap === "number"
      ? output.raw_json.confidence_cap
      : null;
  const noTradeFlag = output.raw_json.no_trade_flag === true;
  const riskNote =
    typeof output.raw_json.risk_note === "string"
      ? output.raw_json.risk_note
      : output.summary;
  const riskFactors = Array.isArray(output.raw_json.risk_factors)
    ? (output.raw_json.risk_factors as string[])
    : output.risks;

  return (
    <section className="rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
      {noTradeFlag ? (
        <div className="mb-4 rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-900 dark:border-red-900 dark:bg-red-950 dark:text-red-200">
          <p className="font-semibold">Watch only — no trade recommended</p>
          <p className="mt-1">{riskNote}</p>
        </div>
      ) : null}

      <div className="mb-4 flex items-center justify-between gap-4">
        <h2 className="text-lg font-semibold text-zinc-950 dark:text-zinc-50">
          Risk Agent
        </h2>
        <span
          className={`rounded-md px-2 py-0.5 text-xs font-medium ${
            noTradeFlag
              ? "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300"
              : riskPenalty >= 35
                ? "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                : "bg-zinc-100 text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300"
          }`}
        >
          penalty {riskPenalty}
        </span>
      </div>

      <p className="text-sm leading-6 text-zinc-600 dark:text-zinc-400">
        {riskNote}
      </p>

      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <div>
          <div className="mb-1 flex justify-between text-xs text-zinc-500">
            <span>Risk penalty</span>
            <span>{riskPenalty}</span>
          </div>
          {scoreBar(riskPenalty)}
        </div>
        <div>
          <div className="mb-1 flex justify-between text-xs text-zinc-500">
            <span>Confidence cap</span>
            <span>
              {confidenceCap !== null
                ? `${Math.round(confidenceCap * 100)}%`
                : "none"}
            </span>
          </div>
          {confidenceCap !== null
            ? scoreBar(Math.round(confidenceCap * 100))
            : scoreBar(0)}
        </div>
      </div>

      {riskFactors.length > 0 ? (
        <div className="mt-5">
          <h3 className="text-xs font-medium uppercase tracking-wide text-zinc-500">
            Risk factors
          </h3>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-zinc-700 dark:text-zinc-300">
            {riskFactors.map((factor, index) => (
              <li key={`${factor}-${index}`}>{factor}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}

function NewsAgentSection({ output }: { output: AgentOutputView }) {
  const catalyst =
    typeof output.raw_json.catalyst === "string"
      ? output.raw_json.catalyst
      : "none";

  return (
    <section className="rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
      <div className="mb-4 flex items-center justify-between gap-4">
        <h2 className="text-lg font-semibold text-zinc-950 dark:text-zinc-50">
          News Agent
        </h2>
        <span className="rounded-md bg-blue-100 px-2 py-0.5 text-xs font-medium text-blue-800 dark:bg-blue-950 dark:text-blue-300">
          catalyst: {catalyst.replace(/_/g, " ")}
        </span>
      </div>

      <p className="text-sm leading-6 text-zinc-600 dark:text-zinc-400">
        {output.summary}
      </p>

      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <div>
          <div className="mb-1 flex justify-between text-xs text-zinc-500">
            <span>News score</span>
            <span>{output.score}</span>
          </div>
          {scoreBar(output.score)}
        </div>
        <div>
          <div className="mb-1 flex justify-between text-xs text-zinc-500">
            <span>Confidence</span>
            <span>{Math.round(output.confidence * 100)}%</span>
          </div>
          {scoreBar(Math.round(output.confidence * 100))}
        </div>
      </div>

      {output.sources.length > 0 ? (
        <div className="mt-5">
          <h3 className="text-xs font-medium uppercase tracking-wide text-zinc-500">
            Sources
          </h3>
          <ul className="mt-2 space-y-2">
            {output.sources.map((source, index) => (
              <li key={`${source.title}-${index}`} className="text-sm">
                {source.url ? (
                  <a
                    href={source.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-blue-600 underline dark:text-blue-400"
                  >
                    {source.title}
                  </a>
                ) : (
                  <span className="text-zinc-700 dark:text-zinc-300">
                    {source.title}
                  </span>
                )}
                {source.published_at ? (
                  <span className="ml-2 text-xs text-zinc-500">
                    {new Date(source.published_at).toLocaleDateString()}
                  </span>
                ) : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}

function AgentSummary({ output }: { output: AgentOutputView }) {
  const label = output.agent_name.replace(/_/g, " ");
  return (
    <div className="rounded-lg border border-zinc-100 px-4 py-3 dark:border-zinc-800">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-medium capitalize text-zinc-800 dark:text-zinc-200">
          {label}
        </h3>
        <span className="text-xs text-zinc-500">score {output.score}</span>
      </div>
      <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
        {output.summary}
      </p>
    </div>
  );
}

export default async function SignalDetailPage({ params }: PageProps) {
  const { id } = await params;

  let detail: Awaited<ReturnType<typeof fetchSignalDetail>>;
  try {
    detail = await fetchSignalDetail(id);
  } catch {
    notFound();
  }

  const { signal, agent_outputs, derived_entry_price, paper_trade_status, paper_trade } =
    detail;
  const newsOutput = agent_outputs.find((o) => o.agent_name === "news_agent");
  const macroOutput = agent_outputs.find((o) => o.agent_name === "macro_agent");
  const fundamentalsOutput = agent_outputs.find(
    (o) => o.agent_name === "fundamentals_agent",
  );
  const riskOutput = agent_outputs.find((o) => o.agent_name === "risk_agent");
  const otherAgents = agent_outputs.filter(
    (o) =>
      !VOTE_AGENT_ORDER.includes(
        o.agent_name as (typeof VOTE_AGENT_ORDER)[number],
      ),
  );

  const isWatchOnly =
    signal.signal_label === "high_risk_no_trade" ||
    signal.recommended_mode === "watch_only";

  return (
    <div className="min-h-full bg-zinc-50 px-6 py-8 font-sans dark:bg-black">
      <div className="mx-auto max-w-3xl">
        <Link
          href="/dashboard"
          className="text-sm font-medium text-zinc-700 underline dark:text-zinc-300"
        >
          Back to dashboard
        </Link>

        <header className="mt-4 rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          {isWatchOnly ? (
            <div className="mb-4 rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-900 dark:border-red-900 dark:bg-red-950 dark:text-red-200">
              <p className="font-semibold">High risk — watch only</p>
              <p className="mt-1">
                This signal is blocked from directional trading due to elevated
                macro, earnings, or volatility risk.
              </p>
            </div>
          ) : null}
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-md bg-zinc-100 px-2 py-0.5 text-xs font-semibold text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300">
              {signal.symbol}
            </span>
            <span className="rounded-md border border-zinc-200 px-2 py-0.5 text-xs capitalize text-zinc-500 dark:border-zinc-700">
              {signal.signal_label.replace(/_/g, " ")}
            </span>
          </div>
          <h1 className="mt-3 text-2xl font-semibold text-zinc-950 dark:text-zinc-50">
            {signal.title}
          </h1>
          <div className="mt-4 flex flex-wrap gap-4 text-sm text-zinc-500">
            <span>Final score: {signal.final_score}</span>
            <span>Confidence: {signal.confidence}%</span>
            <span>Risk: {signal.risk_level}</span>
          </div>
          <div className="mt-4">
            <PaperTradeActions
              signalId={signal.id}
              symbol={signal.symbol}
              isWatchOnly={isWatchOnly}
              derivedEntryPrice={derived_entry_price}
              paperTradeStatus={paper_trade_status}
              paperTrade={paper_trade}
            />
          </div>
        </header>

        <div className="mt-6 space-y-4">
          <SignalOverview
            signal={signal}
            agentOutputs={agent_outputs}
            riskOutput={riskOutput}
          />

          <h2 className="pt-2 text-sm font-medium uppercase tracking-wide text-zinc-500">
            Agent details
          </h2>

          {newsOutput ? (
            <NewsAgentSection output={newsOutput} />
          ) : (
            <p className="text-sm text-zinc-500">No news agent output for this signal.</p>
          )}

          {macroOutput ? (
            <MacroAgentSection output={macroOutput} />
          ) : (
            <p className="text-sm text-zinc-500">No macro agent output for this signal.</p>
          )}

          {fundamentalsOutput ? (
            <FundamentalsAgentSection output={fundamentalsOutput} />
          ) : (
            <p className="text-sm text-zinc-500">
              No fundamentals agent output for this signal.
            </p>
          )}

          {riskOutput ? (
            <RiskAgentSection output={riskOutput} />
          ) : (
            <p className="text-sm text-zinc-500">No risk agent output for this signal.</p>
          )}

          {otherAgents.length > 0 ? (
            <section className="rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
              <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-zinc-500">
                Other agents
              </h2>
              <div className="space-y-3">
                {otherAgents.map((output) => (
                  <AgentSummary key={output.agent_name} output={output} />
                ))}
              </div>
            </section>
          ) : null}

          <section className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-200">
            <p className="font-medium">Invalidation</p>
            <p className="mt-1">{signal.invalidation_condition}</p>
          </section>
        </div>
      </div>
    </div>
  );
}
