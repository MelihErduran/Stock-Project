"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { closePaperTrade, createPaperTrade } from "@/lib/api";
import type { PaperTrade } from "@/types/signals";

type PaperTradeActionsProps = {
  signalId: string;
  symbol: string;
  isWatchOnly: boolean;
  derivedEntryPrice: string | null;
  paperTradeStatus: "none" | "open" | "closed";
  paperTrade: PaperTrade | null;
};

function formatPrice(value: string | null): string {
  if (!value) return "—";
  const num = Number(value);
  return Number.isFinite(num) ? num.toFixed(2) : value;
}

function formatPnl(value: string | null): string {
  if (!value) return "—";
  const num = Number(value);
  if (!Number.isFinite(num)) return value;
  const sign = num > 0 ? "+" : "";
  return `${sign}${num.toFixed(2)}%`;
}

export function PaperTradeActions({
  signalId,
  symbol,
  isWatchOnly,
  derivedEntryPrice,
  paperTradeStatus,
  paperTrade,
}: PaperTradeActionsProps) {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleOpen() {
    setLoading(true);
    setError(null);
    try {
      await createPaperTrade({ signal_run_id: signalId });
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to open paper trade");
    } finally {
      setLoading(false);
    }
  }

  async function handleClose() {
    if (!paperTrade) return;
    setLoading(true);
    setError(null);
    try {
      await closePaperTrade({ trade_id: paperTrade.id });
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to close paper trade");
    } finally {
      setLoading(false);
    }
  }

  if (isWatchOnly) {
    return (
      <div className="rounded-lg border border-zinc-200 bg-zinc-50 px-4 py-3 text-sm text-zinc-600 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-400">
        Paper trading is disabled for watch-only signals.
      </div>
    );
  }

  if (paperTradeStatus === "closed" && paperTrade) {
    const pnl = Number(paperTrade.pnl_percent ?? 0);
    const pnlClass =
      pnl > 0
        ? "text-emerald-600 dark:text-emerald-400"
        : pnl < 0
          ? "text-red-600 dark:text-red-400"
          : "text-zinc-600 dark:text-zinc-400";

    return (
      <div className="rounded-lg border border-zinc-200 bg-zinc-50 px-4 py-3 text-sm dark:border-zinc-800 dark:bg-zinc-900">
        <p className="font-medium text-zinc-800 dark:text-zinc-200">
          Paper trade closed
        </p>
        <p className="mt-1 text-zinc-600 dark:text-zinc-400">
          Entry {formatPrice(paperTrade.entry_price)} → Exit{" "}
          {formatPrice(paperTrade.exit_price)} (GBM model)
        </p>
        <p className={`mt-1 font-semibold ${pnlClass}`}>
          P/L {formatPnl(paperTrade.pnl_percent)}
        </p>
        <Link
          href="/paper-trades"
          className="mt-2 inline-block text-sm font-medium text-blue-600 underline dark:text-blue-400"
        >
          View all paper trades
        </Link>
      </div>
    );
  }

  if (paperTradeStatus === "open" && paperTrade) {
    return (
      <div className="space-y-3 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm dark:border-emerald-900 dark:bg-emerald-950">
        <div>
          <p className="font-medium text-emerald-900 dark:text-emerald-200">
            Paper trade open
          </p>
          <p className="mt-1 text-emerald-800 dark:text-emerald-300">
            {symbol} {paperTrade.direction} @ {formatPrice(paperTrade.entry_price)}
          </p>
          {paperTrade.estimated_exit_price ? (
            <p className="mt-1 text-emerald-800 dark:text-emerald-300">
              Model exit (GBM): ~{formatPrice(paperTrade.estimated_exit_price)}
            </p>
          ) : null}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleClose}
            disabled={loading}
            className="rounded-md bg-emerald-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-800 disabled:opacity-60"
          >
            {loading ? "Closing..." : "Close at model price"}
          </button>
          <Link
            href="/paper-trades"
            className="text-sm font-medium text-emerald-800 underline dark:text-emerald-300"
          >
            All trades
          </Link>
        </div>
        {error ? <p className="text-xs text-red-700 dark:text-red-300">{error}</p> : null}
      </div>
    );
  }

  return (
    <div className="space-y-3 rounded-lg border border-zinc-200 bg-zinc-50 px-4 py-3 text-sm dark:border-zinc-800 dark:bg-zinc-900">
      <div>
        <p className="font-medium text-zinc-800 dark:text-zinc-200">Paper trade</p>
        <p className="mt-1 text-zinc-600 dark:text-zinc-400">
          {derivedEntryPrice
            ? `Entry price will be set automatically at ${formatPrice(derivedEntryPrice)}. Exit uses a GBM model (ATR volatility + signal drift).`
            : "Entry and exit prices are set automatically using the GBM pricing model."}
        </p>
      </div>
      <button
        type="button"
        onClick={handleOpen}
        disabled={loading}
        className="rounded-md bg-zinc-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 disabled:opacity-60 dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-zinc-200"
      >
        {loading ? "Opening..." : "Open paper trade"}
      </button>
      {error ? <p className="text-xs text-red-700 dark:text-red-300">{error}</p> : null}
    </div>
  );
}
