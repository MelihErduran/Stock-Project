import Link from "next/link";

import { DashboardShell } from "@/components/dashboard/DashboardShell";
import { TradeRow } from "@/components/paper-trades/TradeRow";
import { fetchPaperTrades } from "@/lib/api";

export default async function PaperTradesPage() {
  let error: string | null = null;
  let openTrades: Awaited<ReturnType<typeof fetchPaperTrades>>["items"] = [];
  let closedTrades: Awaited<ReturnType<typeof fetchPaperTrades>>["items"] = [];

  try {
    const [openResponse, closedResponse] = await Promise.all([
      fetchPaperTrades("open"),
      fetchPaperTrades("closed"),
    ]);
    openTrades = openResponse.items;
    closedTrades = closedResponse.items;
  } catch (err) {
    error =
      err instanceof Error
        ? err.message
        : "Unable to load paper trades from API";
  }

  const closedPnl = closedTrades
    .map((trade) => Number(trade.pnl_percent ?? 0))
    .filter((value) => Number.isFinite(value));
  const totalPnl = closedPnl.reduce((sum, value) => sum + value, 0);
  const wins = closedPnl.filter((value) => value > 0).length;
  const losses = closedPnl.filter((value) => value < 0).length;

  return (
    <DashboardShell error={error} watchlist={null}>
      <div className="mb-5">
        <Link
          href="/dashboard"
          className="text-sm font-medium text-zinc-600 underline dark:text-zinc-400"
        >
          Back to dashboard
        </Link>
        <h2 className="mt-3 text-lg font-semibold text-zinc-950 dark:text-zinc-50">
          Paper Trades
        </h2>
        <p className="mt-1 text-sm text-zinc-500">
          Open and closed paper trades with realized P/L
        </p>
      </div>

      <div className="mb-6 grid gap-3 sm:grid-cols-3">
        <div className="rounded-xl border border-zinc-200 bg-white px-4 py-3 dark:border-zinc-800 dark:bg-zinc-950">
          <p className="text-xs uppercase tracking-wide text-zinc-500">Open</p>
          <p className="mt-1 text-2xl font-semibold text-zinc-900 dark:text-zinc-100">
            {openTrades.length}
          </p>
        </div>
        <div className="rounded-xl border border-zinc-200 bg-white px-4 py-3 dark:border-zinc-800 dark:bg-zinc-950">
          <p className="text-xs uppercase tracking-wide text-zinc-500">
            Closed P/L
          </p>
          <p
            className={`mt-1 text-2xl font-semibold ${
              totalPnl > 0
                ? "text-emerald-600"
                : totalPnl < 0
                  ? "text-red-600"
                  : "text-zinc-900 dark:text-zinc-100"
            }`}
          >
            {totalPnl >= 0 ? "+" : ""}
            {totalPnl.toFixed(2)}%
          </p>
        </div>
        <div className="rounded-xl border border-zinc-200 bg-white px-4 py-3 dark:border-zinc-800 dark:bg-zinc-950">
          <p className="text-xs uppercase tracking-wide text-zinc-500">
            Win / Loss
          </p>
          <p className="mt-1 text-2xl font-semibold text-zinc-900 dark:text-zinc-100">
            {wins} / {losses}
          </p>
        </div>
      </div>

      <section className="space-y-3">
        <h3 className="text-sm font-medium uppercase tracking-wide text-zinc-500">
          Open trades
        </h3>
        {openTrades.length === 0 ? (
          <div className="rounded-xl border border-dashed border-zinc-300 px-4 py-8 text-center text-sm text-zinc-500 dark:border-zinc-700">
            No open paper trades.
          </div>
        ) : (
          <div className="space-y-3">
            {openTrades.map((trade) => (
              <TradeRow key={trade.id} trade={trade} showCloseForm />
            ))}
          </div>
        )}
      </section>

      <section className="mt-8 space-y-3">
        <h3 className="text-sm font-medium uppercase tracking-wide text-zinc-500">
          Closed trades
        </h3>
        {closedTrades.length === 0 ? (
          <div className="rounded-xl border border-dashed border-zinc-300 px-4 py-8 text-center text-sm text-zinc-500 dark:border-zinc-700">
            No closed paper trades yet.
          </div>
        ) : (
          <div className="space-y-3">
            {closedTrades.map((trade) => (
              <TradeRow key={trade.id} trade={trade} />
            ))}
          </div>
        )}
      </section>
    </DashboardShell>
  );
}
