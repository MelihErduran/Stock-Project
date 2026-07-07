import Link from "next/link";
import { notFound } from "next/navigation";

import { fetchSignalDetail } from "@/lib/api";
import type { AgentOutputView } from "@/types/signals";

type PageProps = {
  params: Promise<{ id: string }>;
};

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

  const { signal, agent_outputs } = detail;
  const newsOutput = agent_outputs.find((o) => o.agent_name === "news_agent");
  const otherAgents = agent_outputs.filter((o) => o.agent_name !== "news_agent");

  return (
    <div className="min-h-full bg-zinc-50 px-6 py-8 font-sans dark:bg-black">
      <div className="mx-auto max-w-3xl">
        <Link
          href="/"
          className="text-sm font-medium text-zinc-700 underline dark:text-zinc-300"
        >
          Back to dashboard
        </Link>

        <header className="mt-4 rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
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
          <p className="mt-2 text-sm leading-6 text-zinc-600 dark:text-zinc-400">
            {signal.summary}
          </p>
          <div className="mt-4 flex flex-wrap gap-4 text-sm text-zinc-500">
            <span>Final score: {signal.final_score}</span>
            <span>Confidence: {signal.confidence}%</span>
            <span>Risk: {signal.risk_level}</span>
          </div>
        </header>

        <div className="mt-6 space-y-4">
          {newsOutput ? (
            <NewsAgentSection output={newsOutput} />
          ) : (
            <p className="text-sm text-zinc-500">No news agent output for this signal.</p>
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
