"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import {
  Alert,
  Badge,
  Button,
  Card,
  Eyebrow,
  Spinner,
  ThemeToggle,
  Wordmark,
  cn,
} from "@/components/ui";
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
  startRobinhoodLink,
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

const STEP_LABELS = ["You", "Portfolio", "Positions", "Evaluate"];

function Stepper({ current }: { current: number }) {
  return (
    <ol className="flex items-center gap-2">
      {STEP_LABELS.map((label, i) => {
        const index = i + 1;
        const state =
          index < current ? "done" : index === current ? "active" : "todo";
        return (
          <li key={label} className="flex min-w-0 flex-1 items-center gap-2">
            <div className="min-w-0 flex-1">
              <div
                className={cn(
                  "h-1 rounded-full transition-colors",
                  state === "todo" ? "bg-surface-3" : "bg-brand",
                )}
              />
              <p
                className={cn(
                  "mt-2 truncate text-[11px] font-medium",
                  state === "active"
                    ? "text-foreground"
                    : state === "done"
                      ? "text-brand"
                      : "text-subtle",
                )}
              >
                {index}. {label}
              </p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}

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
      <div className="flex min-h-full items-center justify-center px-6 py-16">
        <p className="flex items-center gap-2 text-sm text-muted">
          <Spinner /> Checking session…
        </p>
      </div>
    );
  }

  return (
    <div className="flex-1">
      <header className="border-b border-line">
        <div className="mx-auto flex h-14 max-w-2xl items-center justify-between px-5 sm:px-6">
          <Link href="/" aria-label="SignalOS home">
            <Wordmark />
          </Link>
          <div className="flex items-center gap-2">
            {entitlements ? (
              <Badge tone="brand" className="capitalize">
                {entitlements.plan} plan
              </Badge>
            ) : null}
            <ThemeToggle />
          </div>
        </div>
      </header>

      <div className="mx-auto max-w-2xl px-5 py-10 sm:px-6">
        <Eyebrow>Onboarding · step {step} of 4</Eyebrow>
        <h1 className="mt-2.5 text-2xl font-semibold tracking-[-0.02em] text-foreground">
          Set up your daily brief
        </h1>
        <p className="mt-2 text-sm leading-6 text-muted">
          Four short steps. The first evaluation runs as soon as you finish.
          {entitlements
            ? ` Your ${entitlements.plan} plan allows up to ${entitlements.max_positions_per_portfolio} positions.`
            : ""}
        </p>

        <div className="mt-7">
          <Stepper current={step} />
        </div>

        {error ? (
          <Alert tone="error" className="mt-6">
            {error}
          </Alert>
        ) : null}

        {/* ------------------------------------------------ step 1: role */}
        {step === 1 ? (
          <form onSubmit={submitRole} className="mt-6 animate-fade-up space-y-5">
            <Card>
              <fieldset>
                <legend className="text-sm font-medium text-foreground">
                  I am a…
                </legend>
                <div className="mt-3 space-y-2">
                  {ROLES.map((item) => (
                    <label
                      key={item.value}
                      className={cn(
                        "flex cursor-pointer gap-3 rounded-xl border p-3.5 transition-colors",
                        role === item.value
                          ? "border-brand bg-brand-soft/50"
                          : "border-line hover:border-line-strong hover:bg-surface-2",
                      )}
                    >
                      <input
                        type="radio"
                        name="role"
                        checked={role === item.value}
                        onChange={() => setRole(item.value)}
                        className="mt-0.5"
                      />
                      <span>
                        <span className="block text-sm font-medium text-foreground">
                          {item.label}
                        </span>
                        <span className="mt-0.5 block text-xs leading-5 text-muted">
                          {item.hint}
                        </span>
                      </span>
                    </label>
                  ))}
                </div>
              </fieldset>
            </Card>

            <Card>
              <fieldset>
                <legend className="text-sm font-medium text-foreground">
                  Plan
                </legend>
                <div className="mt-3 grid gap-2 sm:grid-cols-3">
                  {(
                    [
                      ["free", "Free", "$0/mo"],
                      ["personal", "Personal", "$19/mo"],
                      ["investor", "Investor", "$39/mo"],
                    ] as const
                  ).map(([value, label, price]) => (
                    <label
                      key={value}
                      className={cn(
                        "cursor-pointer rounded-xl border p-3.5 transition-colors",
                        plan === value
                          ? "border-brand bg-brand-soft/50"
                          : "border-line hover:border-line-strong hover:bg-surface-2",
                      )}
                    >
                      <span className="flex items-center gap-2">
                        <input
                          type="radio"
                          name="plan"
                          checked={plan === value}
                          onChange={() => setPlan(value)}
                        />
                        <span className="text-sm font-medium text-foreground">
                          {label}
                        </span>
                      </span>
                      <span className="mt-1 block pl-6 font-mono text-xs text-subtle">
                        {price}
                      </span>
                    </label>
                  ))}
                </div>
              </fieldset>
            </Card>

            <Button
              type="submit"
              variant="accent"
              size="lg"
              disabled={busy}
              className="w-full"
            >
              {busy ? <Spinner /> : null}
              {busy ? "Saving…" : "Continue"}
            </Button>
          </form>
        ) : null}

        {/* ------------------------------------------- step 2: portfolio */}
        {step === 2 ? (
          <form
            onSubmit={submitPortfolio}
            className="mt-6 animate-fade-up space-y-5"
          >
            <Card className="space-y-4">
              <label className="block">
                <span className="field-label">Portfolio name</span>
                <input
                  value={portfolioName}
                  onChange={(e) => setPortfolioName(e.target.value)}
                  className="field"
                  required
                />
              </label>
              <label className="block">
                <span className="field-label">Timezone</span>
                <select
                  value={timezone}
                  onChange={(e) => setTimezone(e.target.value)}
                  className="field"
                >
                  {TIMEZONES.map((tz) => (
                    <option key={tz} value={tz}>
                      {tz}
                    </option>
                  ))}
                </select>
                <span className="mt-1.5 block text-xs text-subtle">
                  Sets when the nightly evaluation and morning digest land.
                </span>
              </label>
            </Card>
            <Button
              type="submit"
              variant="accent"
              size="lg"
              disabled={busy}
              className="w-full"
            >
              {busy ? <Spinner /> : null}
              {busy ? "Creating…" : "Create portfolio"}
            </Button>
          </form>
        ) : null}

        {/* ------------------------------------------- step 3: positions */}
        {step === 3 ? (
          <div className="mt-6 animate-fade-up space-y-5">
            <Card className="space-y-3">
              <p className="text-sm text-muted">
                Import holdings from Robinhood (read-only), or enter them
                manually below.
              </p>
              <Button
                type="button"
                variant="accent"
                className="w-full"
                disabled={busy}
                onClick={() => {
                  setBusy(true);
                  setError(null);
                  void startRobinhoodLink()
                    .then((res) => {
                      window.location.href = res.portal_url;
                    })
                    .catch((err) => {
                      setError(
                        err instanceof Error
                          ? err.message
                          : "Could not start Robinhood link",
                      );
                      setBusy(false);
                    });
                }}
              >
                Connect Robinhood
              </Button>
            </Card>

            <Card className="space-y-4">
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={csvMode}
                  onChange={(e) =>
                    setCsvMode(e.target.value as "merge" | "replace")
                  }
                  className="field field-sm w-auto"
                  aria-label="CSV upload mode"
                >
                  <option value="replace">Replace</option>
                  <option value="merge">Merge</option>
                </select>
                <label className="inline-flex h-8 cursor-pointer items-center rounded-lg border border-line bg-surface px-3 text-xs font-medium text-foreground transition-colors hover:border-line-strong hover:bg-surface-2">
                  Upload CSV
                  <input
                    type="file"
                    accept=".csv,text/csv"
                    className="hidden"
                    onChange={onCsv}
                  />
                </label>
                <a
                  href="/portfolio-template.csv"
                  className="text-xs text-muted underline underline-offset-2 hover:text-foreground"
                >
                  Download template
                </a>
              </div>

              <form onSubmit={submitPositionsFromPaste} className="space-y-3">
                <label className="block">
                  <span className="field-label">Or paste rows</span>
                  <textarea
                    value={pasteText}
                    onChange={(e) => setPasteText(e.target.value)}
                    rows={7}
                    spellCheck={false}
                    className="field font-mono text-xs leading-5"
                  />
                  <span className="mt-1.5 block text-xs text-subtle">
                    symbol, shares, cost_basis_per_share, acquired_date
                  </span>
                </label>
                <Button
                  type="submit"
                  variant="outline"
                  disabled={busy}
                  className="w-full"
                >
                  {busy ? <Spinner /> : null}
                  {busy ? "Uploading…" : "Preview & save positions"}
                </Button>
              </form>
            </Card>

            {bulkResult ? (
              <Card className="animate-fade-in">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="bull">
                    {bulkResult.accepted.length} accepted
                  </Badge>
                  {bulkResult.rejected.length > 0 ? (
                    <Badge tone="bear">
                      {bulkResult.rejected.length} rejected
                    </Badge>
                  ) : null}
                </div>
                {bulkResult.rejected.length > 0 ? (
                  <ul className="mt-3 max-h-32 space-y-1 overflow-auto text-xs leading-5 text-bear">
                    {bulkResult.rejected.map((r) => (
                      <li key={`${r.row}-${r.symbol}`}>
                        Row {r.row}
                        {r.symbol ? ` (${r.symbol})` : ""}: {r.reason}
                      </li>
                    ))}
                  </ul>
                ) : null}
                {bulkResult.warnings.length > 0 ? (
                  <ul className="mt-3 space-y-1 text-xs leading-5 text-warn">
                    {bulkResult.warnings.map((w) => (
                      <li key={w}>{w}</li>
                    ))}
                  </ul>
                ) : null}
                {bulkResult.accepted.length > 0 ? (
                  <Button
                    type="button"
                    variant="accent"
                    size="lg"
                    className="mt-4 w-full"
                    onClick={() => {
                      setStep(4);
                      setError(null);
                    }}
                  >
                    Continue to first evaluation
                  </Button>
                ) : null}
              </Card>
            ) : null}
          </div>
        ) : null}

        {/* -------------------------------------------- step 4: evaluate */}
        {step === 4 ? (
          <div className="mt-6 animate-fade-up space-y-4">
            <Card>
              <p className="text-sm leading-6 text-muted">
                We&apos;ll run the six-agent pipeline across your positions —
                news, macro, fundamentals, technicals, risk, and fusion. This
                usually takes under a few minutes.
              </p>
              {progress ? (
                <p className="mt-3 flex items-center gap-2 font-mono text-sm text-foreground tnum">
                  <Spinner /> {progress}
                </p>
              ) : null}
            </Card>
            <Button
              type="button"
              variant="accent"
              size="lg"
              onClick={() => void runFirstEvaluation()}
              disabled={busy}
              className="w-full"
            >
              {busy ? <Spinner /> : null}
              {busy ? "Evaluating…" : "Run first evaluation"}
            </Button>
            <Button
              type="button"
              variant="ghost"
              onClick={() => setStep(3)}
              disabled={busy}
              className="w-full"
            >
              Back to positions
            </Button>
          </div>
        ) : null}

        <div className="mt-12 border-t border-line pt-6">
          <ComplianceDisclaimer className="text-xs leading-5 text-subtle" />
          <p className="mt-4 text-sm text-muted">
            Not ready?{" "}
            <Link
              href="/v3/demo"
              className="font-medium text-brand underline underline-offset-2"
            >
              Try the demo portfolio
            </Link>{" "}
            instead.
          </p>
        </div>
      </div>
    </div>
  );
}
