import type { WatchlistItem } from "@/types/signals";

type WatchlistProps = {
  items: WatchlistItem[];
};

function formatChange(pct: string) {
  const value = Number(pct);
  const sign = value >= 0 ? "+" : "";
  return `${sign}${value.toFixed(2)}%`;
}

export function Watchlist({ items }: WatchlistProps) {
  return (
    <aside className="w-full shrink-0 border-b border-zinc-200 bg-white lg:w-64 lg:border-r lg:border-b-0 dark:border-zinc-800 dark:bg-zinc-950">
      <div className="border-b border-zinc-200 px-5 py-4 dark:border-zinc-800">
        <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-zinc-500">
          Watchlist
        </h2>
      </div>
      <ul className="divide-y divide-zinc-100 dark:divide-zinc-900">
        {items.map((item) => {
          const change = Number(item.price_change_pct);
          const isPositive = change >= 0;

          return (
            <li
              key={item.id}
              className="flex items-center justify-between px-5 py-3.5"
            >
              <div>
                <p className="font-semibold text-zinc-950 dark:text-zinc-50">
                  {item.symbol}
                </p>
                <p className="text-xs text-zinc-500">{item.company_name}</p>
              </div>
              <span
                className={`text-sm font-medium ${
                  isPositive ? "text-emerald-600" : "text-red-500"
                }`}
              >
                {formatChange(item.price_change_pct)}
              </span>
            </li>
          );
        })}
      </ul>
    </aside>
  );
}
