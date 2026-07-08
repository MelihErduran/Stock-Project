"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { completeOnboarding } from "@/lib/api";

const PAYMENT_LINK = process.env.NEXT_PUBLIC_PAYMENT_LINK ?? "";

export default function OnboardingPage() {
  const router = useRouter();
  const [role, setRole] = useState<"retail_trader" | "educator">("retail_trader");
  const [plan, setPlan] = useState<"free" | "beta" | "creator">("free");
  const [tickerInput, setTickerInput] = useState("NVDA");
  const [tickers, setTickers] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  function addTicker() {
    const symbol = tickerInput.trim().toUpperCase();
    if (!symbol || tickers.includes(symbol) || tickers.length >= 10) {
      return;
    }
    setTickers([...tickers, symbol]);
    setTickerInput("");
  }

  function removeTicker(symbol: string) {
    setTickers(tickers.filter((item) => item !== symbol));
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const finalTickers =
      tickers.length > 0
        ? tickers
        : tickerInput.trim()
          ? [tickerInput.trim().toUpperCase()]
          : [];

    if (finalTickers.length === 0) {
      setError("Add at least one ticker to your watchlist.");
      return;
    }

    setLoading(true);
    setError(null);
    try {
      await completeOnboarding({ role, plan, tickers: finalTickers });
      router.push("/dashboard");
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Onboarding failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-lg px-6 py-12">
      <p className="text-xs font-medium uppercase tracking-[0.2em] text-zinc-500">
        SignalOS Onboarding
      </p>
      <h1 className="mt-2 text-2xl font-semibold text-zinc-950 dark:text-zinc-50">
        Set up your beta account
      </h1>
      <p className="mt-2 text-sm text-zinc-500">
        Choose your profile, add tickers, and start receiving watchlist alerts.
      </p>

      <form onSubmit={handleSubmit} className="mt-8 space-y-6">
        <fieldset>
          <legend className="text-sm font-medium text-zinc-700 dark:text-zinc-300">
            I am a…
          </legend>
          <div className="mt-2 flex gap-3">
            <label className="flex items-center gap-2 text-sm">
              <input
                type="radio"
                name="role"
                checked={role === "retail_trader"}
                onChange={() => setRole("retail_trader")}
              />
              Retail trader
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="radio"
                name="role"
                checked={role === "educator"}
                onChange={() => setRole("educator")}
              />
              Educator / creator
            </label>
          </div>
        </fieldset>

        <fieldset>
          <legend className="text-sm font-medium text-zinc-700 dark:text-zinc-300">
            Plan
          </legend>
          <div className="mt-2 space-y-2 text-sm">
            <label className="flex items-center gap-2">
              <input
                type="radio"
                name="plan"
                checked={plan === "free"}
                onChange={() => setPlan("free")}
              />
              Free beta (research alerts)
            </label>
            <label className="flex items-center gap-2">
              <input
                type="radio"
                name="plan"
                checked={plan === "beta"}
                onChange={() => setPlan("beta")}
              />
              Paid beta — $29/month
            </label>
            {PAYMENT_LINK ? (
              <a
                href={PAYMENT_LINK}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-block text-sm font-medium text-emerald-600 underline"
              >
                Get beta access (Stripe)
              </a>
            ) : null}
          </div>
        </fieldset>

        <fieldset>
          <legend className="text-sm font-medium text-zinc-700 dark:text-zinc-300">
            Watchlist (1–10 tickers)
          </legend>
          <div className="mt-2 flex gap-2">
            <input
              type="text"
              value={tickerInput}
              onChange={(e) => setTickerInput(e.target.value.toUpperCase())}
              placeholder="NVDA"
              className="flex-1 rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950"
            />
            <button
              type="button"
              onClick={addTicker}
              className="rounded-lg border border-zinc-300 px-3 py-2 text-sm font-medium dark:border-zinc-700"
            >
              Add
            </button>
          </div>
          {tickers.length > 0 ? (
            <div className="mt-3 flex flex-wrap gap-2">
              {tickers.map((symbol) => (
                <button
                  key={symbol}
                  type="button"
                  onClick={() => removeTicker(symbol)}
                  className="rounded-full bg-zinc-100 px-3 py-1 text-xs font-medium text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300"
                >
                  {symbol} ×
                </button>
              ))}
            </div>
          ) : null}
        </fieldset>

        {error ? (
          <p className="text-sm text-red-600 dark:text-red-400">{error}</p>
        ) : null}

        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-500 disabled:opacity-60"
        >
          {loading ? "Saving…" : "Finish setup"}
        </button>
      </form>
    </div>
  );
}
