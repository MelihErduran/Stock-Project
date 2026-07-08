"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { closePaperTrade } from "@/lib/api";
import type { PaperTrade } from "@/types/signals";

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

type CloseTradeFormProps = {
  trade: PaperTrade;
};

export function CloseTradeForm({ trade }: CloseTradeFormProps) {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleClose() {
    setLoading(true);
    setError(null);
    try {
      await closePaperTrade({ trade_id: trade.id });
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to close trade");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-2">
      {trade.estimated_exit_price ? (
        <p className="text-xs text-zinc-600 dark:text-zinc-400">
          Model exit (GBM): ~{formatPrice(trade.estimated_exit_price)}
        </p>
      ) : null}
      <button
        type="button"
        onClick={handleClose}
        disabled={loading}
        className="rounded-md bg-zinc-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 disabled:opacity-60 dark:bg-zinc-100 dark:text-zinc-900"
      >
        {loading ? "Closing..." : "Close at model price"}
      </button>
      {error ? <p className="text-xs text-red-600">{error}</p> : null}
    </div>
  );
}

type TradeRowProps = {
  trade: PaperTrade;
  showCloseForm?: boolean;
};

export function TradeRow({ trade, showCloseForm = false }: TradeRowProps) {
  const pnl = trade.pnl_percent ? Number(trade.pnl_percent) : null;
  const pnlClass =
    pnl === null
      ? "text-zinc-500"
      : pnl > 0
        ? "text-emerald-600 dark:text-emerald-400"
        : pnl < 0
          ? "text-red-600 dark:text-red-400"
          : "text-zinc-600";

  return (
    <div className="rounded-lg border border-zinc-200 px-4 py-3 dark:border-zinc-800">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold text-zinc-900 dark:text-zinc-100">
              {trade.symbol}
            </span>
            <span className="rounded-md bg-zinc-100 px-2 py-0.5 text-xs uppercase text-zinc-600 dark:bg-zinc-900 dark:text-zinc-400">
              {trade.direction}
            </span>
            <span
              className={`rounded-md px-2 py-0.5 text-xs capitalize ${
                trade.status === "open"
                  ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                  : "bg-zinc-100 text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300"
              }`}
            >
              {trade.status}
            </span>
          </div>
          <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
            Entry {formatPrice(trade.entry_price)} at{" "}
            {new Date(trade.entry_time).toLocaleString()}
          </p>
          {trade.status === "closed" ? (
            <p className="text-sm text-zinc-600 dark:text-zinc-400">
              Exit {formatPrice(trade.exit_price)} at{" "}
              {trade.exit_time ? new Date(trade.exit_time).toLocaleString() : "—"}
            </p>
          ) : trade.estimated_exit_price ? (
            <p className="text-sm text-zinc-600 dark:text-zinc-400">
              Model exit ~{formatPrice(trade.estimated_exit_price)}
            </p>
          ) : null}
        </div>
        <div className="text-right">
          <p className={`text-sm font-semibold ${pnlClass}`}>
            {trade.status === "closed" ? `P/L ${formatPnl(trade.pnl_percent)}` : "Open"}
          </p>
          <Link
            href={`/signals/${trade.signal_run_id}`}
            className="mt-1 inline-block text-xs text-blue-600 underline dark:text-blue-400"
          >
            View signal
          </Link>
        </div>
      </div>
      {showCloseForm && trade.status === "open" ? (
        <div className="mt-3 border-t border-zinc-100 pt-3 dark:border-zinc-800">
          <CloseTradeForm trade={trade} />
        </div>
      ) : null}
    </div>
  );
}
