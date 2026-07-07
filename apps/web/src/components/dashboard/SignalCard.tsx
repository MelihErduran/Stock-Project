import Link from "next/link";

import type { Signal } from "@/types/signals";

type SignalCardProps = {
  signal: Signal;
};

const typeStyles: Record<Signal["signal_type"], string> = {
  buy: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300",
  sell: "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300",
  hold: "bg-zinc-100 text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300",
  watch: "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300",
};

function formatRelativeTime(iso: string) {
  const diffMs = Date.now() - new Date(iso).getTime();
  const hours = Math.max(1, Math.round(diffMs / (1000 * 60 * 60)));
  return `${hours}h ago`;
}

export function SignalCard({ signal }: SignalCardProps) {
  return (
    <Link
      href={`/signals/${signal.id}`}
      className="block rounded-xl border border-zinc-200 bg-white p-5 shadow-sm transition hover:border-zinc-300 dark:border-zinc-800 dark:bg-zinc-950 dark:hover:border-zinc-700"
    >
      <div className="flex flex-wrap items-center gap-2">
        <span className="rounded-md bg-zinc-100 px-2 py-0.5 text-xs font-semibold text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300">
          {signal.symbol}
        </span>
        <span
          className={`rounded-md px-2 py-0.5 text-xs font-semibold uppercase ${typeStyles[signal.signal_type]}`}
        >
          {signal.signal_type}
        </span>
        <span className="rounded-md border border-zinc-200 px-2 py-0.5 text-xs text-zinc-500 dark:border-zinc-700">
          {signal.source}
        </span>
      </div>

      <h3 className="mt-3 text-base font-semibold text-zinc-950 dark:text-zinc-50">
        {signal.title}
      </h3>
      <p className="mt-2 text-sm leading-6 text-zinc-600 dark:text-zinc-400">
        {signal.summary}
      </p>

      <div className="mt-4 flex items-center justify-between gap-4">
        <div className="flex-1">
          <div className="mb-1 flex justify-between text-xs text-zinc-500">
            <span>Confidence</span>
            <span>{signal.confidence}%</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
            <div
              className="h-full rounded-full bg-emerald-500"
              style={{ width: `${signal.confidence}%` }}
            />
          </div>
        </div>
        <time
          className="shrink-0 text-xs text-zinc-500"
          dateTime={signal.created_at}
        >
          {formatRelativeTime(signal.created_at)}
        </time>
      </div>
    </Link>
  );
}
