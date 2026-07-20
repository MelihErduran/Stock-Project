"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import { ComplianceDisclaimer } from "@/components/v3/ComplianceDisclaimer";
import {
  bulkUploadV3Csv,
  bulkUpsertV3Positions,
  completeV3Onboarding,
  createV3Portfolio,
  fetchMe,
  fetchV3Entitlements,
  fetchV3SnapshotStatus,
  refreshV3Portfolio,
} from "@/lib/api";
import type { V3BulkPositionsResponse, V3Entitlements } from "@/types/v3";

const TIMEZONES = [
  "America/Los_Angeles",
  "America/Denver",
  "America/Chicago",
  "America/New_York",
  "UTC",
];

type Role = "retail_trader" | "long_term_holder" | "investment_club";

const ROLES: { value: Role; label: string; hint: string }[] = [
  {
    value: "retail_trader",
    label: "Self-directed retail",
    hint: "You actively manage your own brokerage account.",
  },
  {
    value: "long_term_holder",
    label: "Long-term holder",
    hint: "Buy-and-hold — you want periodic check-ins, not day trading.",
  },
  {
    value: "investment_club",
    label: "Investment club",
    hint: "A small group managing a shared book.",
  },
];

const POLL_INTERVAL_MS = 2500;

function parseApiError(message: string): string {
  try {
    const body = JSON.parse(message);
    const detail = body?.detail;
    if (typeof detail === "string") return detail;
    if (detail?.message) return detail.message;
    if (Array.isArray(detail)) {
      return detail.map((d: { msg?: string }) => d.msg).filter(Boolean).join("; ");
    }
  } catch {
    // fall through
  }
  return message || "Something went wrong";
}

function parsePasteRows(text: string) {
  const lines = text
    .trim()
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);
  if (lines.length === 0) return [];

  const first = lines[0].toLowerCase();
  const hasHeader =
    first.includes("symbol") &&
    (first.includes("shares") || first.includes("cost"));
  const dataLines = hasHeader ? lines.slice(1) : lines;

  return dataLines.map((line) => {
    const parts = line.split(/[,\t]/).map((p) => p.trim());
    return {
      symbol: parts[0] ?? "",
      shares: parts[1] ?? "",
      cost_basis_per_share: parts[2] ?? "",
      acquired_date: parts[3] || null,
    };
  });
}

export default function V3OnboardingPage() {
  const router = useRouter();
  const [authReady, setAuthReady] = useState(false);
  const [step, setStep] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [entitlements, setEntitlements] = useState<V3Entitlements | null>(null);

  const [role, setRole] = useState<Role>("retail_trader");
  const [plan, setPlan] = useState<"free" | "personal" | "investor">("free");

  const [portfolioName, setPortfolioName] = useState("My Portfolio");
  const [timezone, setTimezone] = useState("America/New_York");
  const [portfolioId, setPortfolioId] = useState<string | null>(null);

  const [pasteText, setPasteText] = useState(
    "symbol,shares,cost_basis_per_share,acquired_date\nNVDA,100,450.20,2024-03-15\nAAPL,50,180.50,\n",
  );
  const [csvMode, setCsvMode] = useState<"merge" | "replace">("replace");
  const [bulkResult, setBulkResult] = useState<V3BulkPositionsResponse | null>(
    null,
  );
  const [progress, setProgress] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    void fetchMe()
      .then(async () => {
        if (cancelled) return;
        setAuthReady(true);
        try {
          const ents = await fetchV3Entitlements();
          if (!cancelled) setEntitlements(ents);
        } catch {
          // entitlements optional until after role step
        }
      })
      .catch(() => {
        if (!cancelled) {
          router.replace("/login?next=/v3/onboarding");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [router]);

  async function submitRole(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await completeV3Onboarding({ role, plan });
      const ents = await fetchV3Entitlements();
      setEntitlements(ents);
      setStep(2);
    } catch (err) {
      setError(parseApiError(err instanceof Error ? err.message : ""));
    } finally {
      setBusy(false);
    }
  }

  async function submitPortfolio(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const created = await createV3Portfolio({
        name: portfolioName,
        timezone,
      });
      setPortfolioId(created.id);
      setStep(3);
    } catch (err) {
      setError(parseApiError(err instanceof Error ? err.message : ""));
    } finally {
      setBusy(false);
    }
  }

  async function submitPositionsFromPaste(event: FormEvent) {
    event.preventDefault();
    if (!portfolioId) return;
    setBusy(true);
    setError(null);
    setBulkResult(null);
    try {
      const positions = parsePasteRows(pasteText).filter((p) => p.symbol);
      if (positions.length === 0) {
        setError("Paste at least one row (symbol, shares, cost basis).");
        setBusy(false);
        return;
      }
      if (
        entitlements &&
        positions.length > entitlements.max_positions_per_portfolio
      ) {
        setError(
          `Your ${entitlements.plan} plan allows up to ${entitlements.max_positions_per_portfolio} positions. Trim the list or upgrade.`,
        );
        setBusy(false);
        return;
      }
      const result = await bulkUpsertV3Positions(portfolioId, {
        mode: csvMode,
        positions,
      });
      setBulkResult(result);
      if (result.accepted.length === 0) {
        setError("No positions accepted. Fix rejected rows and try again.");
      }
    } catch (err) {
      setError(parseApiError(err instanceof Error ? err.message : ""));
    } finally {
      setBusy(false);
    }
  }

  async function onCsv(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file || !portfolioId) return;
    setBusy(true);
    setError(null);
    setBulkResult(null);
    try {
      const result = await bulkUploadV3Csv(portfolioId, file, csvMode);
      setBulkResult(result);
      if (result.accepted.length === 0) {
        setError("No positions accepted from CSV.");
      }
    } catch (err) {
      setError(parseApiError(err instanceof Error ? err.message : ""));
    } finally {
      setBusy(false);
      event.target.value = "";
    }
  }

  async function runFirstEvaluation() {
    if (!portfolioId) return;
    if (!bulkResult || bulkResult.accepted.length === 0) {
      setError("Add at least one accepted position before evaluating.");
      return;
    }
    setBusy(true);
    setError(null);
    setProgress("Starting evaluation…");
    try {
      const accepted = await refreshV3Portfolio(portfolioId);
      await new Promise<void>((resolve, reject) => {
        const timer = setInterval(async () => {
          try {
            const status = await fetchV3SnapshotStatus(accepted.snapshot_id);
            setProgress(
              `Evaluating ${status.positions_done}/${status.positions_total}…`,
            );
            if (status.status !== "running") {
              clearInterval(timer);
              if (status.status === "failed") {
                reject(new Error(status.error ?? "Evaluation failed"));
              } else {
                resolve();
              }
            }
          } catch (err) {
            clearInterval(timer);
            reject(err);
          }
        }, POLL_INTERVAL_MS);
      });
      router.push("/v3/dashboard");
      router.refresh();
    } catch (err) {
      setError(parseApiError(err instanceof Error ? err.message : ""));
      setProgress(null);
      setBusy(false);
    }
  }

  if (!authReady) {
    return (
      <div className="mx-auto max-w-lg px-6 py-16 text-sm text-zinc-500">
        Checking session…
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-lg px-6 py-12">
      <p className="text-xs font-medium uppercase tracking-[0.2em] text-zinc-500">
        SignalOS · Onboarding
      </p>
      <h1 className="mt-2 text-2xl font-semibold text-zinc-950 dark:text-zinc-50">
        Set up your daily brief
      </h1>
      <p className="mt-2 text-sm text-zinc-500">
        Step {step} of 4
        {entitlements
          ? ` · ${entitlements.plan} plan · up to ${entitlements.max_positions_per_portfolio} positions`
          : ""}
      </p>

      {error ? (
        <p className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      ) : null}

      {step === 1 ? (
        <form onSubmit={submitRole} className="mt-8 space-y-6">
          <fieldset>
            <legend className="text-sm font-medium text-zinc-700 dark:text-zinc-300">
              I am a…
            </legend>
            <div className="mt-3 space-y-3">
              {ROLES.map((item) => (
                <label
                  key={item.value}
                  className="flex cursor-pointer gap-3 rounded-xl border border-zinc-200 p-3 dark:border-zinc-800"
                >
                  <input
                    type="radio"
                    name="role"
                    checked={role === item.value}
                    onChange={() => setRole(item.value)}
                    className="mt-1"
                  />
                  <span>
                    <span className="block text-sm font-medium text-zinc-900 dark:text-zinc-100">
                      {item.label}
                    </span>
                    <span className="mt-0.5 block text-xs text-zinc-500">
                      {item.hint}
                    </span>
                  </span>
                </label>
              ))}
            </div>
          </fieldset>
          <fieldset>
            <legend className="text-sm font-medium text-zinc-700 dark:text-zinc-300">
              Plan
            </legend>
            <div className="mt-2 space-y-2 text-sm">
              {(
                [
                  ["free", "Free"],
                  ["personal", "Personal ($19/mo)"],
                  ["investor", "Investor ($39/mo)"],
                ] as const
              ).map(([value, label]) => (
                <label key={value} className="flex items-center gap-2">
                  <input
                    type="radio"
                    name="plan"
                    checked={plan === value}
                    onChange={() => setPlan(value)}
                  />
                  {label}
                </label>
              ))}
            </div>
          </fieldset>
          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-lg bg-zinc-900 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60 dark:bg-zinc-100 dark:text-zinc-900"
          >
            {busy ? "Saving…" : "Continue"}
          </button>
        </form>
      ) : null}

      {step === 2 ? (
        <form onSubmit={submitPortfolio} className="mt-8 space-y-4">
          <label className="block text-sm">
            <span className="font-medium text-zinc-700 dark:text-zinc-300">
              Portfolio name
            </span>
            <input
              value={portfolioName}
              onChange={(e) => setPortfolioName(e.target.value)}
              className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 dark:border-zinc-700 dark:bg-zinc-950"
              required
            />
          </label>
          <label className="block text-sm">
            <span className="font-medium text-zinc-700 dark:text-zinc-300">
              Timezone
            </span>
            <select
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
              className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 dark:border-zinc-700 dark:bg-zinc-950"
            >
              {TIMEZONES.map((tz) => (
                <option key={tz} value={tz}>
                  {tz}
                </option>
              ))}
            </select>
          </label>
          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-lg bg-zinc-900 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60 dark:bg-zinc-100 dark:text-zinc-900"
          >
            {busy ? "Creating…" : "Create portfolio"}
          </button>
        </form>
      ) : null}

      {step === 3 ? (
        <div className="mt-8 space-y-6">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              value={csvMode}
              onChange={(e) =>
                setCsvMode(e.target.value as "merge" | "replace")
              }
              className="rounded border border-zinc-300 px-2 py-1 dark:border-zinc-700 dark:bg-zinc-950"
            >
              <option value="replace">Replace</option>
              <option value="merge">Merge</option>
            </select>
            <label className="cursor-pointer rounded border border-zinc-300 px-2 py-1 hover:bg-zinc-50 dark:border-zinc-700">
              Upload CSV
              <input
                type="file"
                accept=".csv,text/csv"
                className="hidden"
                onChange={onCsv}
              />
            </label>
            <a href="/portfolio-template.csv" className="text-zinc-500 underline">
              Template
            </a>
          </div>

          <form onSubmit={submitPositionsFromPaste} className="space-y-3">
            <label className="block text-sm">
              <span className="font-medium text-zinc-700 dark:text-zinc-300">
                Or paste rows
              </span>
              <textarea
                value={pasteText}
                onChange={(e) => setPasteText(e.target.value)}
                rows={6}
                className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 font-mono text-xs dark:border-zinc-700 dark:bg-zinc-950"
              />
            </label>
            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-lg border border-zinc-300 px-4 py-2 text-sm font-medium hover:bg-zinc-50 disabled:opacity-60 dark:border-zinc-700"
            >
              {busy ? "Uploading…" : "Preview & save positions"}
            </button>
          </form>

          {bulkResult ? (
            <div className="rounded-xl border border-zinc-200 bg-white p-4 text-sm dark:border-zinc-800 dark:bg-zinc-950">
              <p>
                <strong>{bulkResult.accepted.length}</strong> accepted ·{" "}
                <strong>{bulkResult.rejected.length}</strong> rejected
              </p>
              {bulkResult.rejected.length > 0 ? (
                <ul className="mt-2 max-h-32 space-y-1 overflow-auto text-xs text-red-600">
                  {bulkResult.rejected.map((r) => (
                    <li key={`${r.row}-${r.symbol}`}>
                      Row {r.row}
                      {r.symbol ? ` (${r.symbol})` : ""}: {r.reason}
                    </li>
                  ))}
                </ul>
              ) : null}
              {bulkResult.warnings.length > 0 ? (
                <ul className="mt-2 space-y-1 text-xs text-amber-700">
                  {bulkResult.warnings.map((w) => (
                    <li key={w}>{w}</li>
                  ))}
                </ul>
              ) : null}
              {bulkResult.accepted.length > 0 ? (
                <button
                  type="button"
                  onClick={() => {
                    setStep(4);
                    setError(null);
                  }}
                  className="mt-4 w-full rounded-lg bg-zinc-900 px-4 py-2.5 text-sm font-semibold text-white dark:bg-zinc-100 dark:text-zinc-900"
                >
                  Continue to first evaluation
                </button>
              ) : null}
            </div>
          ) : null}
        </div>
      ) : null}

      {step === 4 ? (
        <div className="mt-8 space-y-4">
          <p className="text-sm text-zinc-600 dark:text-zinc-400">
            We&apos;ll run the six-agent pipeline on your positions. This usually
            takes under a few minutes.
          </p>
          {progress ? (
            <p className="text-sm text-zinc-500">{progress}</p>
          ) : null}
          <button
            type="button"
            onClick={() => void runFirstEvaluation()}
            disabled={busy}
            className="w-full rounded-lg bg-zinc-900 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60 dark:bg-zinc-100 dark:text-zinc-900"
          >
            {busy ? "Evaluating…" : "Run first evaluation"}
          </button>
          <button
            type="button"
            onClick={() => setStep(3)}
            disabled={busy}
            className="w-full text-sm text-zinc-500 underline"
          >
            Back to positions
          </button>
        </div>
      ) : null}

      <div className="mt-10">
        <ComplianceDisclaimer className="text-left text-xs leading-5 text-zinc-500" />
        <p className="mt-4 text-center text-sm text-zinc-500">
          <Link href="/v3/demo" className="underline">
            Try the demo
          </Link>{" "}
          instead
        </p>
      </div>
    </div>
  );
}
