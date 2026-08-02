import Link from "next/link";
import type { ReactNode } from "react";

import { ComplianceDisclaimer } from "@/components/v3/ComplianceDisclaimer";
import { Eyebrow, ThemeToggle, Wordmark } from "@/components/ui";

const HIGHLIGHTS = [
  {
    title: "Anchored to your holdings",
    body: "Shares, cost basis, weight — the brief only covers what you own.",
  },
  {
    title: "Three horizons per position",
    body: "1-day, 5-day, and 20-day bias, each with its own confidence band.",
  },
  {
    title: "Risk you can't see per-ticker",
    body: "Concentration, sector drift, and earnings clustering across the book.",
  },
];

/**
 * Split layout shared by sign-in and sign-up: form on the left, brand panel on
 * the right (collapsed away below `lg`).
 */
export function AuthLayout({
  eyebrow,
  title,
  subtitle,
  children,
  footer,
}: {
  eyebrow: string;
  title: string;
  subtitle: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <div className="grid flex-1 lg:grid-cols-2">
      {/* ------------------------------------------------------------- form */}
      <div className="flex flex-col px-5 py-6 sm:px-8">
        <div className="flex items-center justify-between">
          <Link href="/" aria-label="SignalOS home">
            <Wordmark />
          </Link>
          <ThemeToggle />
        </div>

        <div className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center py-12">
          <div className="animate-fade-up">
            <Eyebrow>{eyebrow}</Eyebrow>
            <h1 className="mt-2.5 text-2xl font-semibold tracking-[-0.02em] text-foreground">
              {title}
            </h1>
            <p className="mt-2 text-sm leading-6 text-muted">{subtitle}</p>
            <div className="mt-8">{children}</div>
            {footer ? <div className="mt-6">{footer}</div> : null}
          </div>
        </div>

        <ComplianceDisclaimer className="mx-auto max-w-sm text-[11px] leading-4 text-subtle" />
      </div>

      {/* ------------------------------------------------------------ brand */}
      <aside className="relative hidden overflow-hidden border-l border-line bg-surface-2/50 lg:flex lg:flex-col lg:justify-center lg:px-12">
        <div className="grid-backdrop pointer-events-none absolute inset-0" />
        <div className="pointer-events-none absolute -right-24 top-1/4 size-[420px] animate-drift rounded-full bg-[radial-gradient(circle_at_center,color-mix(in_srgb,var(--brand)_24%,transparent),transparent_68%)] blur-3xl" />

        <div className="relative max-w-md">
          <p className="text-balance text-2xl font-semibold leading-snug tracking-[-0.02em] text-foreground">
            Every morning, a research desk that only cares about your book.
          </p>

          <ul className="mt-10 space-y-6">
            {HIGHLIGHTS.map((item, i) => (
              <li key={item.title} className="flex gap-4">
                <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-lg border border-line bg-surface font-mono text-[11px] font-semibold text-brand">
                  {String(i + 1).padStart(2, "0")}
                </span>
                <div>
                  <p className="text-sm font-medium text-foreground">
                    {item.title}
                  </p>
                  <p className="mt-1 text-sm leading-6 text-muted">
                    {item.body}
                  </p>
                </div>
              </li>
            ))}
          </ul>

          <div className="mt-12 flex items-center gap-6 border-t border-line pt-6">
            {[
              ["6", "agents"],
              ["3", "horizons"],
              ["1", "brief"],
            ].map(([value, label]) => (
              <div key={label}>
                <p className="font-mono text-xl font-semibold text-foreground">
                  {value}
                </p>
                <p className="text-xs text-subtle">{label}</p>
              </div>
            ))}
          </div>
        </div>
      </aside>
    </div>
  );
}
