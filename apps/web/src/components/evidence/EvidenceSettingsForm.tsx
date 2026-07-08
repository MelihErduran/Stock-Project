"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { updateEvidenceSettings } from "@/lib/api";

type EvidenceSettingsFormProps = {
  activeUsers: number;
  revenueTotal: string;
};

export function EvidenceSettingsForm({
  activeUsers,
  revenueTotal,
}: EvidenceSettingsFormProps) {
  const router = useRouter();
  const [users, setUsers] = useState(String(activeUsers));
  const [revenue, setRevenue] = useState(revenueTotal);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  async function handleSave() {
    setLoading(true);
    setError(null);
    setSaved(false);
    try {
      const active_users = Number(users);
      const revenue_total = revenue;
      if (!Number.isFinite(active_users) || active_users < 0) {
        throw new Error("Enter a valid user count");
      }
      if (Number(revenue_total) < 0) {
        throw new Error("Enter a valid revenue amount");
      }
      await updateEvidenceSettings({ active_users, revenue_total });
      setSaved(true);
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save settings");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950">
      <h3 className="text-sm font-medium text-zinc-800 dark:text-zinc-200">
        Update business metrics
      </h3>
      <p className="mt-1 text-xs text-zinc-500">
        Manually enter active users and revenue for hackathon evidence.
      </p>
      <div className="mt-3 flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-xs text-zinc-600 dark:text-zinc-400">
          Active users
          <input
            type="number"
            min="0"
            value={users}
            onChange={(e) => setUsers(e.target.value)}
            className="w-28 rounded-md border border-zinc-300 bg-white px-2 py-1 text-sm dark:border-zinc-700 dark:bg-zinc-900"
          />
        </label>
        <label className="flex flex-col gap-1 text-xs text-zinc-600 dark:text-zinc-400">
          Revenue total (USD)
          <input
            type="number"
            min="0"
            step="0.01"
            value={revenue}
            onChange={(e) => setRevenue(e.target.value)}
            className="w-32 rounded-md border border-zinc-300 bg-white px-2 py-1 text-sm dark:border-zinc-700 dark:bg-zinc-900"
          />
        </label>
        <button
          type="button"
          onClick={handleSave}
          disabled={loading}
          className="rounded-md bg-zinc-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 disabled:opacity-60 dark:bg-zinc-100 dark:text-zinc-900"
        >
          {loading ? "Saving..." : "Save"}
        </button>
      </div>
      {saved ? (
        <p className="mt-2 text-xs text-emerald-600 dark:text-emerald-400">Saved.</p>
      ) : null}
      {error ? <p className="mt-2 text-xs text-red-600">{error}</p> : null}
    </div>
  );
}
