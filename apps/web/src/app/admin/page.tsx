import Link from "next/link";

import { fetchTechnicalSignals } from "@/lib/api";

export default async function AdminPage() {
  let error: string | null = null;
  let items: Awaited<ReturnType<typeof fetchTechnicalSignals>>["items"] = [];

  try {
    const response = await fetchTechnicalSignals();
    items = response.items;
  } catch (err) {
    error =
      err instanceof Error ? err.message : "Unable to load technical signals";
  }

  return (
    <div className="min-h-full bg-zinc-50 px-6 py-8 font-sans dark:bg-black">
      <div className="mx-auto max-w-6xl">
        <div className="mb-6 flex items-center justify-between">
          <div>
            <p className="text-xs font-medium uppercase tracking-[0.2em] text-zinc-500">
              SignalOS Admin
            </p>
            <h1 className="text-2xl font-semibold text-zinc-950 dark:text-zinc-50">
              Technical signal receipts
            </h1>
            <p className="mt-1 text-sm text-zinc-500">
              Raw TradingView webhook payloads (last 50)
            </p>
          </div>
          <Link
            href="/"
            className="text-sm font-medium text-zinc-700 underline dark:text-zinc-300"
          >
            Back to dashboard
          </Link>
        </div>

        {error ? (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
            {error}
          </div>
        ) : null}

        <div className="overflow-x-auto rounded-xl border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-950">
          <table className="min-w-full text-left text-sm">
            <thead className="border-b border-zinc-200 bg-zinc-50 text-xs uppercase tracking-wide text-zinc-500 dark:border-zinc-800 dark:bg-zinc-900">
              <tr>
                <th className="px-4 py-3">Received</th>
                <th className="px-4 py-3">Symbol</th>
                <th className="px-4 py-3">TF</th>
                <th className="px-4 py-3">Signal</th>
                <th className="px-4 py-3">Score</th>
                <th className="px-4 py-3">Trend</th>
                <th className="px-4 py-3">Mom</th>
                <th className="px-4 py-3">Vol</th>
                <th className="px-4 py-3">Rel Vol</th>
                <th className="px-4 py-3">ATR</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 dark:divide-zinc-900">
              {items.length === 0 ? (
                <tr>
                  <td
                    colSpan={10}
                    className="px-4 py-8 text-center text-zinc-500"
                  >
                    No webhook receipts yet. Run ./signal test-webhook
                  </td>
                </tr>
              ) : (
                items.map((item) => (
                  <tr key={item.id}>
                    <td className="px-4 py-3 whitespace-nowrap text-zinc-600 dark:text-zinc-400">
                      {new Date(item.received_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 font-medium">{item.symbol}</td>
                    <td className="px-4 py-3">{item.timeframe}</td>
                    <td className="px-4 py-3 capitalize">{item.signal}</td>
                    <td className="px-4 py-3">{item.technical_score}</td>
                    <td className="px-4 py-3">{item.trend_score}</td>
                    <td className="px-4 py-3">{item.momentum_score}</td>
                    <td className="px-4 py-3">{item.volume_score}</td>
                    <td className="px-4 py-3">{item.relative_volume}</td>
                    <td className="px-4 py-3">{item.atr ?? "—"}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
