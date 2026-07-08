import { DashboardShell } from "@/components/dashboard/DashboardShell";
import { SignalCard } from "@/components/dashboard/SignalCard";
import { Watchlist } from "@/components/dashboard/Watchlist";
import { TradeRow } from "@/components/paper-trades/TradeRow";
import { fetchPaperTrades, fetchSignals, fetchWatchlist } from "@/lib/api";

export default async function Home() {
  let error: string | null = null;
  let watchlistItems: Awaited<ReturnType<typeof fetchWatchlist>>["items"] = [];
  let signals: Awaited<ReturnType<typeof fetchSignals>>["items"] = [];
  let openTrades: Awaited<ReturnType<typeof fetchPaperTrades>>["items"] = [];

  try {
    const [watchlist, signalsResponse, openTradesResponse] = await Promise.all([
      fetchWatchlist(),
      fetchSignals(),
      fetchPaperTrades("open"),
    ]);
    watchlistItems = watchlist.items;
    signals = signalsResponse.items;
    openTrades = openTradesResponse.items;
  } catch (err) {
    error =
      err instanceof Error
        ? err.message
        : "Unable to load dashboard data from API";
  }

  return (
    <DashboardShell
      error={error}
      watchlist={<Watchlist items={watchlistItems} />}
    >
      <div className="mb-5">
        <h2 className="text-lg font-semibold text-zinc-950 dark:text-zinc-50">
          Open Paper Trades
        </h2>
        <p className="mt-1 text-sm text-zinc-500">
          Active paper positions from recent signals
        </p>
      </div>

      {openTrades.length === 0 ? (
        <div className="mb-8 rounded-xl border border-dashed border-zinc-300 px-6 py-8 text-center text-sm text-zinc-500 dark:border-zinc-700">
          No open paper trades. Open one from a signal detail page.
        </div>
      ) : (
        <div className="mb-8 space-y-3">
          {openTrades.slice(0, 3).map((trade) => (
            <TradeRow key={trade.id} trade={trade} />
          ))}
        </div>
      )}

      <div className="mb-5">
        <h2 className="text-lg font-semibold text-zinc-950 dark:text-zinc-50">
          Today&apos;s Signals
        </h2>
        <p className="mt-1 text-sm text-zinc-500">
          Mock research alerts loaded from the API
        </p>
      </div>

      {signals.length === 0 ? (
        <div className="rounded-xl border border-dashed border-zinc-300 px-6 py-12 text-center text-sm text-zinc-500 dark:border-zinc-700">
          No signals yet. Run migrations and restart the API.
        </div>
      ) : (
        <div className="grid gap-4">
          {signals.map((signal) => (
            <SignalCard key={signal.id} signal={signal} />
          ))}
        </div>
      )}
    </DashboardShell>
  );
}
