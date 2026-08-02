import Link from "next/link";
import type { ReactNode } from "react";

import { LogoutButton } from "@/components/auth/LogoutButton";
import { Alert, ThemeToggle, Wordmark } from "@/components/ui";
import type { User } from "@/types/signals";

import { AppNav, type NavItem } from "./AppNav";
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
  const navItems: NavItem[] = [{ href: "/v3/dashboard", label: "Dashboard" }];
  if (portfolioId) {
    navItems.push(
      { href: `/v3/portfolios/${portfolioId}/history`, label: "History" },
      { href: `/v3/portfolios/${portfolioId}/settings`, label: "Settings" },
    );
  }
  if (user.role === "admin") {
    navItems.push({ href: "/v3/admin/evidence", label: "Evidence" });
  }

  return (
    <div className="flex flex-1 flex-col bg-background">
      <header className="sticky top-0 z-40 border-b border-line glass">
        <div className="mx-auto max-w-7xl px-5 sm:px-6">
          <div className="flex h-14 items-center justify-between gap-4">
            <div className="flex min-w-0 items-center gap-3">
              <Link href="/v3/dashboard" aria-label="SignalOS dashboard">
                <Wordmark />
              </Link>
              <span
                aria-hidden="true"
                className="hidden h-5 w-px bg-line sm:block"
              />
              <h1 className="hidden truncate text-sm font-medium text-muted sm:block">
                {title}
              </h1>
            </div>

            <div className="flex items-center gap-2">
              <span
                className="hidden max-w-[18ch] truncate text-xs text-subtle lg:inline"
                title={user.email}
              >
                {user.email}
              </span>
              <ThemeToggle />
              <LogoutButton />
            </div>
          </div>

          <AppNav items={navItems} />
        </div>
      </header>

      {error ? (
        <div className="mx-auto w-full max-w-7xl px-5 pt-5 sm:px-6">
          <Alert tone="error" title="Something failed to load">
            {error}
          </Alert>
        </div>
      ) : null}

      <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-7 sm:px-6">
        {children}
      </main>

      <footer className="border-t border-line bg-surface">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-5 sm:px-6">
          <ComplianceDisclaimer className="max-w-3xl text-xs leading-5 text-subtle" />
          <Link
            href="/"
            className="text-xs font-medium text-muted hover:text-foreground"
          >
            signalos.app
          </Link>
        </div>
      </footer>
    </div>
  );
}
