import Link from "next/link";
import { redirect } from "next/navigation";

import { LogoutButton } from "@/components/auth/LogoutButton";
import { V3Dashboard } from "@/components/v3/V3Dashboard";
import { fetchMe, fetchV3Portfolios } from "@/lib/api";
import type { V3PortfolioSummary } from "@/types/v3";

export default async function V3DashboardPage() {
  let user;
  try {
    user = await fetchMe();
  } catch {
    redirect("/login");
  }

  let portfolios: V3PortfolioSummary[] = [];
  let error: string | null = null;
  try {
    portfolios = await fetchV3Portfolios();
  } catch (err) {
    error =
      err instanceof Error ? err.message : "Unable to load portfolios from API";
  }

  return (
    <div className="min-h-full bg-zinc-50 font-sans dark:bg-black">
      <header className="border-b border-zinc-200 bg-white px-6 py-4 dark:border-zinc-800 dark:bg-zinc-950">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4">
          <Link href="/v3/dashboard" className="block">
            <p className="text-xs font-medium uppercase tracking-[0.2em] text-zinc-500">
              SignalOS
            </p>
            <h1 className="text-xl font-semibold text-zinc-950 dark:text-zinc-50">
              Daily Portfolio Brief
            </h1>
          </Link>
          <div className="flex flex-wrap items-center justify-end gap-4">
            <span className="hidden text-sm text-zinc-500 sm:inline">
              {user.email}
            </span>
            <Link
              href="/dashboard"
              className="text-sm font-medium text-zinc-600 underline dark:text-zinc-400"
            >
              v1 dashboard
            </Link>
            <LogoutButton />
          </div>
        </div>
      </header>

      {error ? (
        <div className="border-b border-red-200 bg-red-50 px-6 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      ) : null}

      <main className="mx-auto max-w-6xl px-6 py-6">
        <V3Dashboard portfolios={portfolios} />
      </main>

      <footer className="border-t border-zinc-200 bg-white px-6 py-4 text-center text-xs leading-5 text-zinc-500 dark:border-zinc-800 dark:bg-zinc-950">
        Research context on your own holdings — directional bias, risk flags,
        and what to watch. Not investment advice; no buy, sell, or hold
        recommendations.
      </footer>
    </div>
  );
}
