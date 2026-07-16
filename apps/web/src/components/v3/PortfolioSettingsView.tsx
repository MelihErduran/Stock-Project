"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import {
  bulkUploadV3Csv,
  createV3Position,
  deleteV3Position,
  fetchV3Portfolio,
  refreshV3Portfolio,
  updateV3Portfolio,
  updateV3Position,
} from "@/lib/api";
import type { V3PortfolioDetail, V3Position } from "@/types/v3";

import { formatMoney } from "./format";

const TIMEZONES = [
  "America/Los_Angeles",
  "America/Denver",
  "America/Chicago",
  "America/New_York",
  "UTC",
];

type Props = { portfolioId: string };

export function PortfolioSettingsView({ portfolioId }: Props) {
  const [portfolio, setPortfolio] = useState<V3PortfolioDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [holdingsDirty, setHoldingsDirty] = useState(false);
  const [saving, setSaving] = useState(false);

  const [name, setName] = useState("");
  const [timezone, setTimezone] = useState("America/New_York");
  const [digestEnabled, setDigestEnabled] = useState(false);
  const [digestHour, setDigestHour] = useState(8);

  const [newSymbol, setNewSymbol] = useState("");
  const [newShares, setNewShares] = useState("");
  const [newCost, setNewCost] = useState("");
  const [csvMode, setCsvMode] = useState<"merge" | "replace">("merge");

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const detail = await fetchV3Portfolio(portfolioId);
      setPortfolio(detail);
      setName(detail.name);
      setTimezone(detail.timezone);
      setDigestEnabled(detail.email_digest_enabled);
      setDigestHour(detail.email_digest_hour);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load portfolio");
    } finally {
      setLoading(false);
    }
  }, [portfolioId]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void load();
    }, 0);
    return () => clearTimeout(timer);
  }, [load]);

  async function saveSettings(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      const updated = await updateV3Portfolio(portfolioId, {
        name,
        timezone,
        weight_preset: portfolio?.weight_preset ?? "balanced",
        email_digest_enabled: digestEnabled,
        email_digest_hour: digestHour,
      });
      setPortfolio(updated);
      setMessage("Settings saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  async function addPosition(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      await createV3Position(portfolioId, {
        symbol: newSymbol,
        shares: newShares,
        cost_basis_per_share: newCost,
      });
      setNewSymbol("");
      setNewShares("");
      setNewCost("");
      setHoldingsDirty(true);
      setMessage("Position added. Refresh the portfolio to re-evaluate.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Add failed");
    }
  }

  async function savePosition(position: V3Position, form: HTMLFormElement) {
    const data = new FormData(form);
    setError(null);
    try {
      await updateV3Position(portfolioId, position.id, {
        symbol: String(data.get("symbol") || position.symbol),
        shares: String(data.get("shares") || position.shares),
        cost_basis_per_share: String(
          data.get("cost_basis_per_share") || position.cost_basis_per_share,
        ),
        acquired_date: (data.get("acquired_date") as string) || null,
      });
      setHoldingsDirty(true);
      setMessage("Position updated. Refresh the portfolio to re-evaluate.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed");
    }
  }

  async function removePosition(positionId: string) {
    if (!confirm("Delete this position?")) return;
    setError(null);
    try {
      await deleteV3Position(portfolioId, positionId);
      setHoldingsDirty(true);
      setMessage("Position removed. Refresh the portfolio to re-evaluate.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  async function onCsv(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setError(null);
    try {
      const result = await bulkUploadV3Csv(portfolioId, file, csvMode);
      setHoldingsDirty(true);
      setMessage(
        `CSV ${csvMode}: ${result.accepted.length} accepted, ${result.rejected.length} rejected.`,
      );
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "CSV upload failed");
    } finally {
      event.target.value = "";
    }
  }

  async function reevaluate() {
    setError(null);
    try {
      await refreshV3Portfolio(portfolioId);
      setHoldingsDirty(false);
      setMessage("Evaluation started. Return to the dashboard to watch progress.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Refresh failed");
    }
  }

  if (loading) {
    return <p className="text-sm text-zinc-500">Loading settings…</p>;
  }
  if (!portfolio) {
    return (
      <p className="text-sm text-red-600">{error ?? "Portfolio not found"}</p>
    );
  }

  return (
    <div className="space-y-8">
      <div>
        <Link href="/v3/dashboard" className="text-xs text-zinc-500 underline">
          ← Dashboard
        </Link>
        <h2 className="mt-2 text-2xl font-semibold text-zinc-950 dark:text-zinc-50">
          {portfolio.name} · Settings
        </h2>
      </div>

      {message ? (
        <p className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
          {message}
        </p>
      ) : null}
      {error ? (
        <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
          {error}
        </p>
      ) : null}
      {holdingsDirty ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 dark:border-amber-800 dark:bg-amber-950">
          <p className="text-sm text-amber-900 dark:text-amber-200">
            Holdings changed. Re-evaluate to update the daily brief.
          </p>
          <button
            type="button"
            onClick={reevaluate}
            className="rounded-lg bg-zinc-900 px-3 py-1.5 text-sm font-medium text-white dark:bg-zinc-100 dark:text-zinc-900"
          >
            Re-evaluate now
          </button>
        </div>
      ) : null}

      <form
        onSubmit={saveSettings}
        className="space-y-4 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950"
      >
        <h3 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
          Portfolio
        </h3>
        <label className="block text-sm">
          <span className="text-zinc-500">Name</span>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 dark:border-zinc-700 dark:bg-zinc-900"
            required
          />
        </label>
        <label className="block text-sm">
          <span className="text-zinc-500">Timezone</span>
          <select
            value={timezone}
            onChange={(e) => setTimezone(e.target.value)}
            className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 dark:border-zinc-700 dark:bg-zinc-900"
          >
            {TIMEZONES.map((tz) => (
              <option key={tz} value={tz}>
                {tz}
              </option>
            ))}
          </select>
        </label>
        <p className="text-xs text-zinc-400">
          Weight preset: <strong>{portfolio.weight_preset}</strong> (balanced
          only in MVP)
        </p>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={digestEnabled}
            onChange={(e) => setDigestEnabled(e.target.checked)}
          />
          Morning email digest (Personal+ plans)
        </label>
        <label className="block text-sm">
          <span className="text-zinc-500">Digest hour (local)</span>
          <input
            type="number"
            min={0}
            max={23}
            value={digestHour}
            onChange={(e) => setDigestHour(Number(e.target.value))}
            className="mt-1 w-24 rounded-lg border border-zinc-300 bg-white px-3 py-2 dark:border-zinc-700 dark:bg-zinc-900"
          />
        </label>
        <button
          type="submit"
          disabled={saving}
          className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
        >
          {saving ? "Saving…" : "Save settings"}
        </button>
      </form>

      <section className="space-y-4 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
            Holdings ({portfolio.positions.length})
          </h3>
          <div className="flex items-center gap-2 text-xs">
            <select
              value={csvMode}
              onChange={(e) => setCsvMode(e.target.value as "merge" | "replace")}
              className="rounded border border-zinc-300 px-2 py-1 dark:border-zinc-700 dark:bg-zinc-900"
            >
              <option value="merge">CSV merge</option>
              <option value="replace">CSV replace</option>
            </select>
            <label className="cursor-pointer rounded border border-zinc-300 px-2 py-1 hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-900">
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
              className="text-zinc-500 underline"
            >
              Template
            </a>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="text-xs uppercase tracking-wider text-zinc-400">
              <tr>
                <th className="py-2 pr-2">Symbol</th>
                <th className="py-2 pr-2">Shares</th>
                <th className="py-2 pr-2">Cost / share</th>
                <th className="py-2 pr-2">Acquired</th>
                <th className="py-2">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 dark:divide-zinc-900">
              {portfolio.positions.map((position) => (
                <tr key={position.id}>
                  <td colSpan={5} className="py-2">
                    <form
                      className="grid grid-cols-5 items-center gap-2"
                      onSubmit={(e) => {
                        e.preventDefault();
                        void savePosition(position, e.currentTarget);
                      }}
                    >
                      <input
                        name="symbol"
                        defaultValue={position.symbol}
                        className="rounded border border-zinc-300 px-2 py-1 font-medium dark:border-zinc-700 dark:bg-zinc-900"
                      />
                      <input
                        name="shares"
                        defaultValue={position.shares}
                        className="rounded border border-zinc-300 px-2 py-1 dark:border-zinc-700 dark:bg-zinc-900"
                      />
                      <input
                        name="cost_basis_per_share"
                        defaultValue={position.cost_basis_per_share}
                        className="rounded border border-zinc-300 px-2 py-1 dark:border-zinc-700 dark:bg-zinc-900"
                        title={formatMoney(position.cost_basis_per_share)}
                      />
                      <input
                        name="acquired_date"
                        type="date"
                        defaultValue={position.acquired_date ?? ""}
                        className="rounded border border-zinc-300 px-2 py-1 dark:border-zinc-700 dark:bg-zinc-900"
                      />
                      <div className="flex gap-2">
                        <button
                          type="submit"
                          className="text-xs font-medium text-indigo-600 underline"
                        >
                          Save
                        </button>
                        <button
                          type="button"
                          onClick={() => void removePosition(position.id)}
                          className="text-xs font-medium text-red-600 underline"
                        >
                          Delete
                        </button>
                      </div>
                    </form>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <form
          onSubmit={addPosition}
          className="grid gap-2 border-t border-zinc-100 pt-4 sm:grid-cols-4 dark:border-zinc-900"
        >
          <input
            placeholder="Symbol"
            value={newSymbol}
            onChange={(e) => setNewSymbol(e.target.value)}
            className="rounded-lg border border-zinc-300 px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900"
            required
          />
          <input
            placeholder="Shares"
            value={newShares}
            onChange={(e) => setNewShares(e.target.value)}
            className="rounded-lg border border-zinc-300 px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900"
            required
          />
          <input
            placeholder="Cost / share"
            value={newCost}
            onChange={(e) => setNewCost(e.target.value)}
            className="rounded-lg border border-zinc-300 px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900"
            required
          />
          <button
            type="submit"
            className="rounded-lg border border-zinc-300 px-3 py-2 text-sm font-medium hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-900"
          >
            Add position
          </button>
        </form>
      </section>
    </div>
  );
}
