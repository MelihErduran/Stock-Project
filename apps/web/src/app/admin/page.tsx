import Link from "next/link";

import { fetchAlerts, fetchTechnicalSignals } from "@/lib/api";

function statusClass(status: string): string {
  if (status === "sent") {
    return "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300";
  }
  if (status === "failed") {
    return "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300";
  }
  if (status === "skipped") {
    return "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300";
  }
  return "bg-zinc-100 text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300";
}

export default async function AdminPage() {
  let error: string | null = null;
  let technicalItems: Awaited<ReturnType<typeof fetchTechnicalSignals>>["items"] =
    [];
  let alerts: Awaited<ReturnType<typeof fetchAlerts>>["items"] = [];

  try {
    const [technicalResponse, alertsResponse] = await Promise.all([
      fetchTechnicalSignals(),
      fetchAlerts(),
    ]);
    technicalItems = technicalResponse.items;
    alerts = alertsResponse.items;
  } catch (err) {
    error =
      err instanceof Error ? err.message : "Unable to load admin data from API";
  }

  return (
    <div className="min-h-full bg-zinc-50 px-6 py-8 font-sans dark:bg-black">
      <div className="mx-auto max-w-6xl">
        <div className="mb-6 flex items-center justify-between">
          <div>
            <p className="text-xs font-medium uppercase tracking-[0.2em] text-zinc-500">
              SignalOS Admin
            </p>
            <h1 className="text-2xl font-semibold text-zinc-950 dark:text-zinc-50">
              Operations
            </h1>
            <p className="mt-1 text-sm text-zinc-500">
              Webhook receipts and email alert log
            </p>
          </div>
          <div className="flex gap-4 text-sm">
            <Link
              href="/evidence"
              className="font-medium text-zinc-600 underline dark:text-zinc-400"
            >
              Evidence
            </Link>
            <Link
              href="/dashboard"
              className="font-medium text-zinc-700 underline dark:text-zinc-300"
            >
              Back to dashboard
            </Link>
          </div>
        </div>

        {error ? (
          <div className="mb-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
            {error}
          </div>
        ) : null}

        <section className="mb-8">
          <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-zinc-500">
            Alert log
          </h2>
          <div className="overflow-x-auto rounded-xl border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-950">
            <table className="min-w-full text-left text-sm">
              <thead className="border-b border-zinc-200 bg-zinc-50 text-xs uppercase tracking-wide text-zinc-500 dark:border-zinc-800 dark:bg-zinc-900">
                <tr>
                  <th className="px-4 py-3">Created</th>
                  <th className="px-4 py-3">Signal</th>
                  <th className="px-4 py-3">Symbol</th>
                  <th className="px-4 py-3">Recipient</th>
                  <th className="px-4 py-3">Subject</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Sent</th>
                  <th className="px-4 py-3">Error</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 dark:divide-zinc-900">
                {alerts.length === 0 ? (
                  <tr>
                    <td
                      colSpan={8}
                      className="px-4 py-8 text-center text-zinc-500"
                    >
                      No alerts yet. Configure SMTP in apps/api/.env and send a
                      webhook.
                    </td>
                  </tr>
                ) : (
                  alerts.map((alert) => (
                    <tr key={alert.id}>
                      <td className="px-4 py-3 whitespace-nowrap text-zinc-600 dark:text-zinc-400">
                        {new Date(alert.created_at).toLocaleString()}
                      </td>
                      <td className="px-4 py-3 text-xs">
                        {alert.signal_run_id ? (
                          alert.symbol ? (
                            <Link
                              href={`/signals/${alert.signal_run_id}`}
                              className="font-medium text-emerald-700 underline dark:text-emerald-400"
                            >
                              View
                            </Link>
                          ) : (
                            <span className="rounded-md bg-amber-100 px-2 py-0.5 text-amber-800 dark:bg-amber-950 dark:text-amber-300">
                              Missing
                            </span>
                          )
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="px-4 py-3 font-medium">
                        {alert.symbol ?? "—"}
                      </td>
                      <td className="px-4 py-3 text-zinc-600 dark:text-zinc-400">
                        {alert.recipient}
                      </td>
                      <td className="max-w-xs truncate px-4 py-3">
                        {alert.subject}
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`rounded-md px-2 py-0.5 text-xs capitalize ${statusClass(alert.status)}`}
                        >
                          {alert.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-zinc-600 dark:text-zinc-400">
                        {alert.sent_at
                          ? new Date(alert.sent_at).toLocaleString()
                          : "—"}
                      </td>
                      <td className="max-w-xs truncate px-4 py-3 text-xs text-red-600 dark:text-red-400">
                        {alert.error_message ?? "—"}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>

        <section>
          <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-zinc-500">
            Technical signal receipts
          </h2>
          <div className="overflow-x-auto rounded-xl border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-950">
            <table className="min-w-full text-left text-sm">
              <thead className="border-b border-zinc-200 bg-zinc-50 text-xs uppercase tracking-wide text-zinc-500 dark:border-zinc-800 dark:bg-zinc-900">
                <tr>
                  <th className="px-4 py-3">Received</th>
                  <th className="px-4 py-3">Symbol</th>
                  <th className="px-4 py-3">TF</th>
                  <th className="px-4 py-3">Signal</th>
                  <th className="px-4 py-3">Score</th>
                  <th className="px-4 py-3">Trend</th>
                  <th className="px-4 py-3">Mom</th>
                  <th className="px-4 py-3">Vol</th>
                  <th className="px-4 py-3">Rel Vol</th>
                  <th className="px-4 py-3">ATR</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 dark:divide-zinc-900">
                {technicalItems.length === 0 ? (
                  <tr>
                    <td
                      colSpan={10}
                      className="px-4 py-8 text-center text-zinc-500"
                    >
                      No webhook receipts yet. Run ./signal test-webhook
                    </td>
                  </tr>
                ) : (
                  technicalItems.map((item) => (
                    <tr key={item.id}>
                      <td className="px-4 py-3 whitespace-nowrap text-zinc-600 dark:text-zinc-400">
                        {new Date(item.received_at).toLocaleString()}
                      </td>
                      <td className="px-4 py-3 font-medium">{item.symbol}</td>
                      <td className="px-4 py-3">{item.timeframe}</td>
                      <td className="px-4 py-3 capitalize">{item.signal}</td>
                      <td className="px-4 py-3">{item.technical_score}</td>
                      <td className="px-4 py-3">{item.trend_score}</td>
                      <td className="px-4 py-3">{item.momentum_score}</td>
                      <td className="px-4 py-3">{item.volume_score}</td>
                      <td className="px-4 py-3">{item.relative_volume}</td>
                      <td className="px-4 py-3">{item.atr ?? "—"}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  );
}
