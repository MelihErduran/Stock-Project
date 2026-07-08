import Link from "next/link";
import type { ReactNode } from "react";

import { LogoutButton } from "@/components/auth/LogoutButton";
import type { User } from "@/types/signals";

type DashboardShellProps = {
  user?: User | null;
  watchlist?: ReactNode;
  children: ReactNode;
  error?: string | null;
};

export function DashboardShell({
  user,
  watchlist,
  children,
  error,
}: DashboardShellProps) {
  const isAdmin = user?.role === "admin";

  return (
    <div className="min-h-full bg-zinc-50 font-sans dark:bg-black">
      <header className="border-b border-zinc-200 bg-white px-6 py-4 dark:border-zinc-800 dark:bg-zinc-950">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4">
          <div>
            <Link href="/dashboard" className="block">
              <p className="text-xs font-medium uppercase tracking-[0.2em] text-zinc-500">
                SignalOS
              </p>
              <h1 className="text-xl font-semibold text-zinc-950 dark:text-zinc-50">
                Market Dashboard
              </h1>
            </Link>
          </div>
          <div className="flex flex-wrap items-center justify-end gap-4">
            {user ? (
              <span className="hidden text-sm text-zinc-500 sm:inline">
                {user.email}
              </span>
            ) : null}
            <Link
              href="/paper-trades"
              className="text-sm font-medium text-zinc-600 underline dark:text-zinc-400"
            >
              Paper trades
            </Link>
            {isAdmin ? (
              <>
                <Link
                  href="/evidence"
                  className="text-sm font-medium text-zinc-600 underline dark:text-zinc-400"
                >
                  Evidence
                </Link>
                <Link
                  href="/admin"
                  className="text-sm font-medium text-zinc-600 underline dark:text-zinc-400"
                >
                  Admin
                </Link>
              </>
            ) : null}
            <LogoutButton />
          </div>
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

      <footer className="border-t border-zinc-200 bg-white px-6 py-4 text-center text-xs leading-5 text-zinc-500 dark:border-zinc-800 dark:bg-zinc-950">
        This is educational market research and paper-trading analysis, not
        personalized financial advice. Do not trade solely based on these
        signals.
      </footer>
    </div>
  );
}
