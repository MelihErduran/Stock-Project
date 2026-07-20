import Link from "next/link";
import { Fraunces, Source_Sans_3 } from "next/font/google";

import {
  ComplianceDisclaimer,
} from "@/components/v3/ComplianceDisclaimer";

const display = Fraunces({
  subsets: ["latin"],
  variable: "--font-landing-display",
  display: "swap",
});

const body = Source_Sans_3({
  subsets: ["latin"],
  variable: "--font-landing-body",
  display: "swap",
});

function ProductFlowMock() {
  return (
    <div
      className="relative mx-auto w-full max-w-lg"
      aria-hidden="true"
    >
      <div className="absolute -inset-8 rounded-full bg-[radial-gradient(circle_at_50%_40%,rgba(15,118,110,0.18),transparent_65%)]" />
      <div className="relative grid gap-3">
        <div className="animate-[fadeUp_1.2s_ease-out_both] rounded-xl border border-teal-900/10 bg-white/80 px-4 py-3 shadow-sm backdrop-blur">
          <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-teal-800/70">
            1 · Upload
          </p>
          <p className="mt-1 font-[family-name:var(--font-landing-body)] text-sm text-slate-700">
            CSV · NVDA, AAPL, MSFT…
          </p>
          <div className="mt-2 h-1.5 w-2/3 rounded-full bg-teal-700/20">
            <div className="h-full w-3/4 rounded-full bg-teal-700/70" />
          </div>
        </div>
        <div className="animate-[fadeUp_1.2s_ease-out_0.25s_both] rounded-xl border border-slate-900/10 bg-white/85 px-4 py-3 shadow-sm backdrop-blur">
          <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">
            2 · Dashboard
          </p>
          <div className="mt-2 flex items-end justify-between gap-3">
            <div>
              <p className="text-lg font-semibold tracking-tight text-slate-900">
                $248,750
              </p>
              <p className="text-xs text-teal-700">+0.74% today</p>
            </div>
            <div className="flex gap-1">
              <span className="h-8 w-2 rounded-sm bg-teal-600/80" />
              <span className="h-5 w-2 rounded-sm bg-slate-300" />
              <span className="h-10 w-2 rounded-sm bg-teal-700/50" />
              <span className="h-6 w-2 rounded-sm bg-slate-300" />
            </div>
          </div>
        </div>
        <div className="animate-[fadeUp_1.2s_ease-out_0.5s_both] rounded-xl border border-slate-900/10 bg-white/90 px-4 py-3 shadow-sm backdrop-blur">
          <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">
            3 · Position card
          </p>
          <div className="mt-2 flex items-center justify-between">
            <p className="text-sm font-semibold text-slate-900">NVDA</p>
            <p className="text-xs text-teal-700">5D cautious bullish</p>
          </div>
          <p className="mt-1 text-xs leading-5 text-slate-600">
            Bias softened; earnings timing raises attention.
          </p>
        </div>
      </div>
      <style>{`
        @keyframes fadeUp {
          from { opacity: 0; transform: translateY(12px); }
          to { opacity: 1; transform: translateY(0); }
        }
      `}</style>
    </div>
  );
}

const TILES = [
  {
    title: "Your positions, not a watchlist",
    body: "Everything is anchored to the stocks you already own — shares, cost basis, and day-over-day change.",
  },
  {
    title: "Multi-horizon, six agents",
    body: "1-day, 5-day, and 20-day directional reads explained by news, macro, fundamentals, technicals, risk, and fusion.",
  },
  {
    title: "Portfolio-wide risk mirror",
    body: "Concentration, sector, macro, and earnings-cluster flags that no single ticker card can show alone.",
  },
];

const PLANS = [
  {
    name: "Free",
    price: "$0",
    bullets: [
      "1 portfolio · 10 positions",
      "Nightly evaluation",
      "1 on-demand refresh / day",
    ],
  },
  {
    name: "Personal",
    price: "$19",
    bullets: [
      "3 portfolios · 50 positions",
      "Morning email digest",
      "3 refreshes / day · weight presets",
    ],
  },
  {
    name: "Investor",
    price: "$39",
    bullets: [
      "10 portfolios · 200 positions",
      "10 refreshes / day · priority queue",
      "PDF brief · week-over-week compare",
    ],
  },
];

export default function LandingPage() {
  return (
    <div
      className={`${display.variable} ${body.variable} min-h-full text-slate-900`}
      style={{ fontFamily: "var(--font-landing-body), system-ui, sans-serif" }}
    >
      <div className="relative overflow-hidden bg-[linear-gradient(165deg,#e8f2f0_0%,#f4f7f6_38%,#dce8e6_72%,#c5d9d4_100%)]">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_20%_0%,rgba(15,118,110,0.14),transparent_50%),radial-gradient(ellipse_at_90%_20%,rgba(30,58,68,0.08),transparent_45%)]" />
        <header className="relative z-10 px-6 py-5">
          <div className="mx-auto flex max-w-6xl items-center justify-between">
            <p
              className="text-2xl font-semibold tracking-[-0.03em] text-slate-900 sm:text-3xl"
              style={{ fontFamily: "var(--font-landing-display), Georgia, serif" }}
            >
              SignalOS
            </p>
            <div className="flex items-center gap-4 text-sm">
              <Link href="/login" className="text-slate-600 underline">
                Sign in
              </Link>
              <Link
                href="/signup?next=/v3/onboarding"
                className="rounded-lg bg-teal-800 px-3 py-1.5 font-semibold text-white hover:bg-teal-700"
              >
                Sign up
              </Link>
            </div>
          </div>
        </header>

        <section className="relative z-10 mx-auto grid max-w-6xl gap-12 px-6 pb-20 pt-10 lg:grid-cols-[1.15fr_0.85fr] lg:items-center lg:pb-28 lg:pt-16">
          <div>
            <p
              className="text-4xl font-semibold tracking-[-0.04em] text-slate-950 sm:text-5xl lg:text-[3.4rem] lg:leading-[1.08]"
              style={{ fontFamily: "var(--font-landing-display), Georgia, serif" }}
            >
              SignalOS
            </p>
            <h1 className="mt-5 max-w-xl text-2xl font-medium leading-snug tracking-tight text-slate-800 sm:text-3xl">
              Every morning, we tell you what to pay attention to on the stocks
              you actually own.
            </h1>
            <p className="mt-4 max-w-lg text-base leading-7 text-slate-600">
              Upload your holdings once. Get a multi-horizon research brief —
              directional bias, factors, and portfolio risk — not buy/sell advice.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link
                href="/v3/demo"
                className="rounded-lg bg-teal-800 px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-700"
              >
                Try the demo portfolio
              </Link>
              <Link
                href="/signup?next=/v3/onboarding"
                className="rounded-lg border border-slate-800/20 bg-white/70 px-5 py-2.5 text-sm font-semibold text-slate-800 backdrop-blur hover:bg-white"
              >
                Sign up
              </Link>
            </div>
          </div>
          <ProductFlowMock />
        </section>
      </div>

      <main className="bg-[#f7faf9]">
        <section className="mx-auto max-w-6xl px-6 py-16">
          <div className="grid gap-10 md:grid-cols-3">
            {TILES.map((tile) => (
              <div key={tile.title}>
                <h2
                  className="text-xl font-semibold tracking-tight text-slate-900"
                  style={{
                    fontFamily: "var(--font-landing-display), Georgia, serif",
                  }}
                >
                  {tile.title}
                </h2>
                <p className="mt-3 text-sm leading-6 text-slate-600">
                  {tile.body}
                </p>
              </div>
            ))}
          </div>
        </section>

        <section className="border-y border-slate-200/80 bg-white px-6 py-16">
          <div className="mx-auto max-w-6xl">
            <h2
              className="text-2xl font-semibold tracking-tight text-slate-900"
              style={{
                fontFamily: "var(--font-landing-display), Georgia, serif",
              }}
            >
              Pricing
            </h2>
            <p className="mt-2 text-sm text-slate-600">
              Start free. Upgrade when you need more positions, refreshes, or
              the morning digest.
            </p>
            <div className="mt-8 grid gap-6 sm:grid-cols-3">
              {PLANS.map((plan) => (
                <div
                  key={plan.name}
                  className="border-t-2 border-teal-800/30 pt-4"
                >
                  <p className="text-sm font-medium uppercase tracking-[0.14em] text-slate-500">
                    {plan.name}
                  </p>
                  <p className="mt-1 text-3xl font-semibold tracking-tight text-slate-900">
                    {plan.price}
                    <span className="text-base font-normal text-slate-500">
                      /mo
                    </span>
                  </p>
                  <ul className="mt-4 space-y-2 text-sm text-slate-600">
                    {plan.bullets.map((b) => (
                      <li key={b}>· {b}</li>
                    ))}
                  </ul>
                  {plan.name !== "Free" &&
                  process.env.NEXT_PUBLIC_PAYMENT_LINK ? (
                    <a
                      href={process.env.NEXT_PUBLIC_PAYMENT_LINK}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="mt-5 inline-block text-sm font-semibold text-teal-800 underline"
                    >
                      Upgrade with Stripe
                    </a>
                  ) : null}
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-6 py-12 text-center">
          <ComplianceDisclaimer className="mx-auto max-w-2xl text-xs leading-5 text-slate-500" />
          <p className="mt-6 text-sm text-slate-500">
            Looking for the classic signal dashboard?{" "}
            <Link href="/dashboard" className="font-medium text-teal-800 underline">
              Open v1
            </Link>{" "}
            or{" "}
            <Link href="/login" className="font-medium text-teal-800 underline">
              sign in
            </Link>
            .
          </p>
        </section>
      </main>
    </div>
  );
}
