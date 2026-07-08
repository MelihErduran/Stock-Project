"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { addWatchlistItem, removeWatchlistItem } from "@/lib/api";
import type { WatchlistItem } from "@/types/signals";

type WatchlistPanelProps = {
  items: WatchlistItem[];
};

function formatChange(pct: string) {
  const value = Number(pct);
  const sign = value >= 0 ? "+" : "";
  return `${sign}${value.toFixed(2)}%`;
}

export function WatchlistPanel({ items: initialItems }: WatchlistPanelProps) {
  const router = useRouter();
  const [items, setItems] = useState(initialItems);
  const [symbol, setSymbol] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleAdd(event: FormEvent) {
    event.preventDefault();
    if (!symbol.trim()) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const item = (await addWatchlistItem(symbol.trim())) as WatchlistItem;
      setItems((current) => [...current, item]);
      setSymbol("");
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add ticker");
    } finally {
      setLoading(false);
    }
  }

  async function handleRemove(id: string) {
    setError(null);
    try {
      await removeWatchlistItem(id);
      setItems((current) => current.filter((item) => item.id !== id));
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to remove ticker");
    }
  }

  return (
    <aside className="w-full shrink-0 border-b border-zinc-200 bg-white lg:w-64 lg:border-r lg:border-b-0 dark:border-zinc-800 dark:bg-zinc-950">
      <div className="border-b border-zinc-200 px-5 py-4 dark:border-zinc-800">
        <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-zinc-500">
          Watchlist
        </h2>
        <form onSubmit={handleAdd} className="mt-3 flex gap-2">
          <input
            type="text"
            value={symbol}
            onChange={(e) => setSymbol(e.target.value.toUpperCase())}
            placeholder="Add ticker"
            className="min-w-0 flex-1 rounded-md border border-zinc-300 bg-white px-2 py-1.5 text-sm dark:border-zinc-700 dark:bg-zinc-950"
          />
          <button
            type="submit"
            disabled={loading}
            className="rounded-md bg-emerald-600 px-2.5 py-1.5 text-xs font-semibold text-white disabled:opacity-60"
          >
            Add
          </button>
        </form>
        {error ? (
          <p className="mt-2 text-xs text-red-600 dark:text-red-400">{error}</p>
        ) : null}
      </div>
      <ul className="divide-y divide-zinc-100 dark:divide-zinc-900">
        {items.length === 0 ? (
          <li className="px-5 py-6 text-sm text-zinc-500">
            Add at least one ticker to see matching signals.
          </li>
        ) : (
          items.map((item) => {
            const change = Number(item.price_change_pct);
            const isPositive = change >= 0;

            return (
              <li
                key={item.id}
                className="flex items-center justify-between gap-2 px-5 py-3.5"
              >
                <div>
                  <p className="font-semibold text-zinc-950 dark:text-zinc-50">
                    {item.symbol}
                  </p>
                  <p className="text-xs text-zinc-500">{item.company_name}</p>
                </div>
                <div className="flex items-center gap-2">
                  <span
                    className={`text-sm font-medium ${
                      isPositive ? "text-emerald-600" : "text-red-500"
                    }`}
                  >
                    {formatChange(item.price_change_pct)}
                  </span>
                  <button
                    type="button"
                    onClick={() => handleRemove(item.id)}
                    className="text-xs text-zinc-400 hover:text-red-500"
                    aria-label={`Remove ${item.symbol}`}
                  >
                    ×
                  </button>
                </div>
              </li>
            );
          })
        )}
      </ul>
    </aside>
  );
}
