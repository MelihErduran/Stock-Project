import Link from "next/link";
import type { ReactNode } from "react";

import { LogoutButton } from "@/components/auth/LogoutButton";
import type { User } from "@/types/signals";

import { ComplianceDisclaimer } from "./ComplianceDisclaimer";

type Props = {
  user: User;
  title?: string;
  portfolioId?: string;
  children: ReactNode;
  error?: string | null;
};

export function V3Shell({
  user,
  title = "Daily Portfolio Brief",
  portfolioId,
  children,
  error,
}: Props) {
  const isAdmin = user.role === "admin";

  return (
    <div className="min-h-full bg-zinc-50 font-sans dark:bg-black">
      <header className="border-b border-zinc-200 bg-white px-6 py-4 dark:border-zinc-800 dark:bg-zinc-950">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4">
          <Link href="/v3/dashboard" className="block">
            <p className="text-xs font-medium uppercase tracking-[0.2em] text-zinc-500">
              SignalOS
            </p>
            <h1 className="text-xl font-semibold text-zinc-950 dark:text-zinc-50">
              {title}
            </h1>
          </Link>
          <div className="flex flex-wrap items-center justify-end gap-4">
            <span className="hidden text-sm text-zinc-500 sm:inline">
              {user.email}
            </span>
            <Link
              href="/v3/dashboard"
              className="text-sm font-medium text-zinc-600 underline dark:text-zinc-400"
            >
              Dashboard
            </Link>
            {portfolioId ? (
              <>
                <Link
                  href={`/v3/portfolios/${portfolioId}/settings`}
                  className="text-sm font-medium text-zinc-600 underline dark:text-zinc-400"
                >
                  Settings
                </Link>
                <Link
                  href={`/v3/portfolios/${portfolioId}/history`}
                  className="text-sm font-medium text-zinc-600 underline dark:text-zinc-400"
                >
                  History
                </Link>
              </>
            ) : null}
            {isAdmin ? (
              <Link
                href="/v3/admin/evidence"
                className="text-sm font-medium text-zinc-600 underline dark:text-zinc-400"
              >
                Evidence
              </Link>
            ) : null}
            <Link
              href="/dashboard"
              className="text-sm font-medium text-zinc-600 underline dark:text-zinc-400"
            >
              v1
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

      <main className="mx-auto max-w-6xl px-6 py-6">{children}</main>

      <footer className="border-t border-zinc-200 bg-white px-6 py-4 dark:border-zinc-800 dark:bg-zinc-950">
        <ComplianceDisclaimer />
      </footer>
    </div>
  );
}
