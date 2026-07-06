import type { ReactNode } from "react";

type DashboardShellProps = {
  watchlist: ReactNode;
  children: ReactNode;
  error?: string | null;
};

export function DashboardShell({
  watchlist,
  children,
  error,
}: DashboardShellProps) {
  return (
    <div className="min-h-full bg-zinc-50 font-sans dark:bg-black">
      <header className="border-b border-zinc-200 bg-white px-6 py-4 dark:border-zinc-800 dark:bg-zinc-950">
        <div className="mx-auto flex max-w-6xl items-center justify-between">
          <div>
            <p className="text-xs font-medium uppercase tracking-[0.2em] text-zinc-500">
              SignalOS
            </p>
            <h1 className="text-xl font-semibold text-zinc-950 dark:text-zinc-50">
              Market Dashboard
            </h1>
          </div>
          <span className="hidden text-sm text-zinc-500 sm:inline">
            Paper trading · Mock data
          </span>
        </div>
      </header>

      {error ? (
        <div className="border-b border-red-200 bg-red-50 px-6 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      ) : null}

      <div className="mx-auto flex max-w-6xl flex-col lg:flex-row">
        {watchlist}
        <main className="flex-1 px-6 py-6">{children}</main>
      </div>
    </div>
  );
}
