import Link from "next/link";

import { SignalCard } from "@/components/dashboard/SignalCard";
import type { Signal } from "@/types/signals";

const PAYMENT_LINK = process.env.NEXT_PUBLIC_PAYMENT_LINK ?? "";

const demoSignal: Signal = {
  id: "demo-signal",
  symbol: "NVDA",
  signal_type: "buy",
  title: "Cautious bullish signal",
  summary:
    "Trend positive with supportive news flow. Risk agent flagged medium volatility — paper trade only.",
  confidence: 72,
  source: "fusion_v4",
  created_at: new Date().toISOString(),
};

export default function LandingPage() {
  return (
    <div className="min-h-full bg-zinc-50 font-sans text-zinc-950 dark:bg-black dark:text-zinc-50">
      <header className="border-b border-zinc-200 bg-white px-6 py-4 dark:border-zinc-800 dark:bg-zinc-950">
        <div className="mx-auto flex max-w-5xl items-center justify-between">
          <p className="text-xs font-medium uppercase tracking-[0.2em] text-zinc-500">
            SignalOS
          </p>
          <div className="flex items-center gap-4 text-sm">
            <Link href="/login?demo=1" className="text-zinc-600 underline dark:text-zinc-400">
              Try demo
            </Link>
            <Link
              href="/login"
              className="font-medium text-zinc-700 underline dark:text-zinc-300"
            >
              Sign in
            </Link>
            <Link
              href="/signup"
              className="rounded-lg bg-emerald-600 px-3 py-1.5 font-semibold text-white hover:bg-emerald-500"
            >
              Sign up
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-6 py-16">
        <section className="max-w-3xl">
          <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">
            Explainable AI market signals for paper trading
          </h1>
          <p className="mt-5 text-lg leading-8 text-zinc-600 dark:text-zinc-400">
            SignalOS combines technical alerts, news, macro events, fundamentals,
            and risk warnings into auditable research briefs — so you can track
            ideas without guessing why a signal fired.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              href="/signup"
              className="rounded-lg bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-500"
            >
              Start free beta
            </Link>
            <Link
              href="/login?demo=1"
              className="rounded-lg border border-zinc-300 px-5 py-2.5 text-sm font-semibold dark:border-zinc-700"
            >
              Try demo account
            </Link>
            {PAYMENT_LINK ? (
              <a
                href={PAYMENT_LINK}
                target="_blank"
                rel="noopener noreferrer"
                className="rounded-lg border border-emerald-300 px-5 py-2.5 text-sm font-semibold text-emerald-700 dark:border-emerald-800 dark:text-emerald-300"
              >
                Get beta access — $29/mo
              </a>
            ) : null}
          </div>
        </section>

        <section className="mt-20 grid gap-10 lg:grid-cols-2">
          <div>
            <h2 className="text-xl font-semibold">The problem</h2>
            <p className="mt-3 text-sm leading-7 text-zinc-600 dark:text-zinc-400">
              Traders juggle chart alerts, headlines, and macro noise with no
              single audit trail. Most tools hide the reasoning, skip risk context,
              and push live trading before you have evidence the signal works.
            </p>
            <ul className="mt-4 space-y-2 text-sm text-zinc-600 dark:text-zinc-400">
              <li>• Fragmented signals across apps and Discord channels</li>
              <li>• No agent vote breakdown or invalidation rules</li>
              <li>• No paper-trading track record before going live</li>
            </ul>
          </div>
          <div className="pointer-events-none opacity-95">
            <p className="mb-3 text-xs font-medium uppercase tracking-wide text-zinc-500">
              Demo preview
            </p>
            <SignalCard signal={demoSignal} />
          </div>
        </section>

        <section className="mt-20 rounded-2xl border border-zinc-200 bg-white p-8 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-xl font-semibold">Early beta pricing</h2>
          <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
            Daily AI market briefs, custom watchlist alerts, and paper-trading
            performance tracking.
          </p>
          <div className="mt-6 grid gap-4 sm:grid-cols-2">
            <div className="rounded-xl border border-zinc-200 p-5 dark:border-zinc-800">
              <p className="text-sm font-medium text-zinc-500">Individuals</p>
              <p className="mt-1 text-2xl font-semibold">$29<span className="text-base font-normal text-zinc-500">/month</span></p>
            </div>
            <div className="rounded-xl border border-zinc-200 p-5 dark:border-zinc-800">
              <p className="text-sm font-medium text-zinc-500">Creators / communities</p>
              <p className="mt-1 text-2xl font-semibold">$99<span className="text-base font-normal text-zinc-500">/month</span></p>
            </div>
          </div>
          {PAYMENT_LINK ? (
            <a
              href={PAYMENT_LINK}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-6 inline-block rounded-lg bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-500"
            >
              Pay with Stripe
            </a>
          ) : (
            <p className="mt-6 text-sm text-zinc-500">
              Set <code className="text-xs">NEXT_PUBLIC_PAYMENT_LINK</code> to your
              Stripe Checkout URL.
            </p>
          )}
        </section>
      </main>

      <footer className="border-t border-zinc-200 bg-white px-6 py-6 text-center text-xs leading-5 text-zinc-500 dark:border-zinc-800 dark:bg-zinc-950">
        SignalOS provides educational market research and paper-trading analysis
        only. It is not personalized financial advice. Do not trade solely based
        on these signals.
      </footer>
    </div>
  );
}
