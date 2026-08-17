"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import {
  Alert,
  Badge,
  Button,
  Card,
  CardHeader,
  Skeleton,
  Spinner,
} from "@/components/ui";
import {
  bulkUploadV3Csv,
  createV3Position,
  deleteV3Position,
  disconnectBroker,
  downloadV3BriefPdf,
  fetchBrokerConnections,
  fetchV3DigestPreview,
  fetchV3Entitlements,
  fetchV3Portfolio,
  openStripeBillingPortal,
  refreshV3Portfolio,
  startRobinhoodLink,
  syncBrokerConnection,
  updateV3Portfolio,
  updateV3Position,
} from "@/lib/api";
import type {
  BrokerConnection,
  V3DigestPreview,
  V3Entitlements,
  V3PortfolioDetail,
  V3Position,
} from "@/types/v3";

import { formatMoney } from "./format";

const TIMEZONES = [
  "America/Los_Angeles",
  "America/Denver",
  "America/Chicago",
  "America/New_York",
  "UTC",
];

const WEIGHT_PRESETS = ["balanced", "aggressive", "conservative"] as const;

/** Shared column template for the holdings header and each editable row. */
const HOLDING_GRID =
  "grid grid-cols-[1.1fr_0.9fr_1fr_1.1fr_9rem] gap-2";

type Props = { portfolioId: string };

export function PortfolioSettingsView({ portfolioId }: Props) {
  const [portfolio, setPortfolio] = useState<V3PortfolioDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [holdingsDirty, setHoldingsDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [entitlements, setEntitlements] = useState<V3Entitlements | null>(null);

  const [name, setName] = useState("");
  const [timezone, setTimezone] = useState("America/New_York");
  const [weightPreset, setWeightPreset] = useState("balanced");
  const [digestEnabled, setDigestEnabled] = useState(false);
  const [digestHour, setDigestHour] = useState(8);
  const [preview, setPreview] = useState<V3DigestPreview | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [pdfLoading, setPdfLoading] = useState(false);
  const [portalLoading, setPortalLoading] = useState(false);
  const [connections, setConnections] = useState<BrokerConnection[]>([]);
  const [brokerBusy, setBrokerBusy] = useState(false);

  const [newSymbol, setNewSymbol] = useState("");
  const [newShares, setNewShares] = useState("");
  const [newCost, setNewCost] = useState("");
  const [csvMode, setCsvMode] = useState<"merge" | "replace">("merge");

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [detail, ents, brokerLinks] = await Promise.all([
        fetchV3Portfolio(portfolioId),
        fetchV3Entitlements().catch(() => null),
        fetchBrokerConnections().catch(() => [] as BrokerConnection[]),
      ]);
      setPortfolio(detail);
      setName(detail.name);
      setTimezone(detail.timezone);
      setWeightPreset(detail.weight_preset || "balanced");
      setDigestEnabled(detail.email_digest_enabled);
      setDigestHour(detail.email_digest_hour);
      setEntitlements(ents);
      setConnections(brokerLinks);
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
        weight_preset: entitlements?.weight_presets_allowed
          ? weightPreset
          : "balanced",
        email_digest_enabled: digestEnabled,
        email_digest_hour: digestHour,
      });
      setPortfolio(updated);
      setWeightPreset(updated.weight_preset);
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

  async function loadPreview() {
    setPreviewLoading(true);
    setPreviewError(null);
    try {
      const data = await fetchV3DigestPreview(portfolioId);
      setPreview(data);
    } catch (err) {
      setPreview(null);
      setPreviewError(
        err instanceof Error ? err.message : "Preview unavailable",
      );
    } finally {
      setPreviewLoading(false);
    }
  }

  if (loading) {
    return (
      <div className="space-y-5">
        <Skeleton className="h-14 w-72 rounded-xl" />
        <Skeleton className="h-72 rounded-2xl" />
        <Skeleton className="h-48 rounded-2xl" />
      </div>
    );
  }
  if (!portfolio) {
    return <Alert tone="error">{error ?? "Portfolio not found"}</Alert>;
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <Link
          href="/v3/dashboard"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-muted transition-colors hover:text-foreground"
        >
          <span aria-hidden="true">←</span> Dashboard
        </Link>
        <h2 className="mt-3 text-xl font-semibold tracking-tight text-foreground">
          {portfolio.name}
        </h2>
        <p className="mt-1 text-sm text-muted">
          Portfolio settings, delivery, billing, and holdings.
        </p>
      </div>

      {message ? <Alert tone="success">{message}</Alert> : null}
      {error ? <Alert tone="error">{error}</Alert> : null}
      {holdingsDirty ? (
        <Alert
          tone="warn"
          title="Holdings changed"
          action={
            <Button type="button" size="sm" onClick={reevaluate}>
              Re-evaluate now
            </Button>
          }
        >
          Re-evaluate to update the daily brief.
        </Alert>
      ) : null}

      {/* ------------------------------------------------------ portfolio */}
      <Card as="section">
        <CardHeader
          title="Portfolio"
          hint="Name, timezone, agent weighting, and the morning digest."
        />
        <form onSubmit={saveSettings} className="mt-5 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block">
              <span className="field-label">Name</span>
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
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
            </label>
          </div>

          <label className="block">
            <span className="field-label">Weight preset</span>
            {entitlements?.weight_presets_allowed ? (
              <select
                value={weightPreset}
                onChange={(e) => setWeightPreset(e.target.value)}
                className="field capitalize"
              >
                {WEIGHT_PRESETS.map((preset) => (
                  <option key={preset} value={preset}>
                    {preset}
                  </option>
                ))}
              </select>
            ) : (
              <>
                <select value="balanced" disabled className="field capitalize">
                  <option value="balanced">balanced</option>
                </select>
                <p className="mt-1.5 text-xs leading-5 text-subtle">
                  Balanced only on Free. Upgrade to Personal or Investor to
                  choose aggressive or conservative.
                </p>
              </>
            )}
          </label>

          <div className="rounded-xl border border-line bg-surface-2/60 p-4">
            <label className="flex cursor-pointer items-start gap-3">
              <input
                type="checkbox"
                checked={digestEnabled}
                onChange={(e) => setDigestEnabled(e.target.checked)}
                className="mt-0.5"
              />
              <span>
                <span className="block text-sm font-medium text-foreground">
                  Morning email digest
                </span>
                <span className="mt-0.5 block text-xs text-subtle">
                  Available on Personal and Investor plans.
                </span>
              </span>
            </label>
            <label className="mt-4 block">
              <span className="field-label">Digest hour (local)</span>
              <input
                type="number"
                min={0}
                max={23}
                value={digestHour}
                onChange={(e) => setDigestHour(Number(e.target.value))}
                className="field field-sm w-24 font-mono"
              />
            </label>
          </div>

          <div className="flex justify-end border-t border-line pt-4">
            <Button type="submit" disabled={saving}>
              {saving ? <Spinner /> : null}
              {saving ? "Saving…" : "Save settings"}
            </Button>
          </div>
        </form>
      </Card>

      {/* -------------------------------------------------------- billing */}
      <Card as="section">
        <CardHeader
          title="Billing & exports"
          hint="Manage your Stripe subscription, or export the daily brief as a PDF."
        />
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            disabled={portalLoading}
            onClick={() => {
              setPortalLoading(true);
              setMessage(null);
              void openStripeBillingPortal()
                .then((url) => {
                  window.location.href = url;
                })
                .catch((err) => {
                  setError(
                    err instanceof Error
                      ? err.message
                      : "Could not open billing portal",
                  );
                })
                .finally(() => setPortalLoading(false));
            }}
          >
            {portalLoading ? <Spinner /> : null}
            {portalLoading ? "Opening…" : "Manage subscription"}
          </Button>
          {entitlements?.pdf_export_allowed ? (
            <Button
              type="button"
              variant="outline"
              disabled={pdfLoading}
              onClick={() => {
                setPdfLoading(true);
                setMessage(null);
                void downloadV3BriefPdf(portfolioId)
                  .then(() => setMessage("PDF brief downloaded."))
                  .catch((err) => {
                    setError(
                      err instanceof Error ? err.message : "PDF export failed",
                    );
                  })
                  .finally(() => setPdfLoading(false));
              }}
            >
              {pdfLoading ? <Spinner /> : null}
              {pdfLoading ? "Exporting…" : "Download PDF brief"}
            </Button>
          ) : (
            <Badge tone="brand">PDF brief unlocks on Investor</Badge>
          )}
        </div>
      </Card>

      {/* ------------------------------------------------- digest preview */}
      <Card as="section">
        <CardHeader
          title="Digest preview"
          hint="See today's would-be morning email without sending it."
          action={
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void loadPreview()}
              disabled={previewLoading}
            >
              {previewLoading ? <Spinner /> : null}
              {previewLoading ? "Loading…" : "Preview email"}
            </Button>
          }
        />
        {previewError ? (
          <p className="mt-3 text-sm text-warn">{previewError}</p>
        ) : null}
        {preview ? (
          <div className="mt-4 space-y-3">
            <p className="text-sm text-foreground">
              <span className="text-subtle">Subject:</span> {preview.subject}
            </p>
            <pre className="max-h-48 overflow-auto whitespace-pre-wrap rounded-xl border border-line bg-surface-2 p-3.5 font-mono text-xs leading-5 text-muted">
              {preview.text_body}
            </pre>
            <iframe
              title="Digest HTML preview"
              srcDoc={preview.html_body}
              className="h-80 w-full rounded-xl border border-line bg-white"
              sandbox=""
            />
          </div>
        ) : null}
      </Card>

      {/* ----------------------------------------------- linked accounts */}
      <Card as="section">
        <CardHeader
          title="Linked accounts"
          hint="Read-only Robinhood sync via SnapTrade. Signal OS never stores your brokerage password."
        />
        <div className="mt-4 space-y-3">
          {connections.length === 0 ? (
            <p className="text-sm text-muted">
              No brokerage linked yet. Connect Robinhood to import holdings
              automatically.
            </p>
          ) : (
            connections.map((conn) => (
              <div
                key={conn.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-2/40 px-3.5 py-3"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-medium text-foreground">
                      {conn.account_name || "Robinhood"}
                    </span>
                    <Badge
                      tone={
                        conn.status === "active"
                          ? "bull"
                          : conn.status === "broken"
                            ? "bear"
                            : "brand"
                      }
                    >
                      {conn.status}
                    </Badge>
                  </div>
                  <p className="mt-1 text-xs text-subtle">
                    {conn.position_count} positions
                    {conn.last_synced_at
                      ? ` · last synced ${new Date(conn.last_synced_at).toLocaleString()}`
                      : ""}
                    {conn.last_sync_error
                      ? ` · ${conn.last_sync_error}`
                      : ""}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {conn.status === "broken" ? (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={brokerBusy}
                      onClick={() => {
                        setBrokerBusy(true);
                        void startRobinhoodLink()
                          .then((res) => {
                            window.location.href = res.portal_url;
                          })
                          .catch((err) => {
                            setError(
                              err instanceof Error
                                ? err.message
                                : "Reconnect failed",
                            );
                          })
                          .finally(() => setBrokerBusy(false));
                      }}
                    >
                      Reconnect
                    </Button>
                  ) : null}
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={brokerBusy || conn.status === "pending"}
                    onClick={() => {
                      setBrokerBusy(true);
                      void syncBrokerConnection(conn.id)
                        .then(() => {
                          setMessage("Sync queued.");
                          return load();
                        })
                        .catch((err) => {
                          setError(
                            err instanceof Error ? err.message : "Sync failed",
                          );
                        })
                        .finally(() => setBrokerBusy(false));
                    }}
                  >
                    Sync now
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="text-bear hover:bg-bear-soft hover:text-bear"
                    disabled={brokerBusy}
                    onClick={() => {
                      setBrokerBusy(true);
                      void disconnectBroker(conn.id)
                        .then(() => {
                          setMessage("Robinhood disconnected.");
                          return load();
                        })
                        .catch((err) => {
                          setError(
                            err instanceof Error
                              ? err.message
                              : "Disconnect failed",
                          );
                        })
                        .finally(() => setBrokerBusy(false));
                    }}
                  >
                    Disconnect
                  </Button>
                </div>
              </div>
            ))
          )}
          <Button
            type="button"
            variant="accent"
            disabled={brokerBusy}
            onClick={() => {
              setBrokerBusy(true);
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
                })
                .finally(() => setBrokerBusy(false));
            }}
          >
            {brokerBusy ? <Spinner /> : null}
            Connect Robinhood
          </Button>
        </div>
      </Card>

      {/* ------------------------------------------------------- holdings */}
      <Card as="section" padded={false}>
        <div className="p-5">
          <CardHeader
            title={`Holdings (${portfolio.positions.length})`}
            hint="Edit inline, upload a CSV, or add a single position below. Synced Robinhood rows are read-only."
            action={
              <div className="flex items-center gap-2">
                <select
                  value={csvMode}
                  onChange={(e) =>
                    setCsvMode(e.target.value as "merge" | "replace")
                  }
                  className="field field-sm w-auto"
                  aria-label="CSV upload mode"
                >
                  <option value="merge">CSV merge</option>
                  <option value="replace">CSV replace</option>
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
                  Template
                </a>
              </div>
            }
          />
        </div>

        {/* One editable form per row, so a CSS grid (not a table) keeps the
            header labels aligned with the inputs beneath them. */}
        <div className="overflow-x-auto border-t border-line">
          <div className="min-w-[720px]">
            <div className={`${HOLDING_GRID} border-b border-line bg-surface-2/50 px-4 py-2.5`}>
              {["Symbol", "Shares", "Cost / share", "Acquired"].map(
                (heading) => (
                  <span
                    key={heading}
                    className="text-[10px] font-semibold uppercase tracking-[0.14em] text-subtle"
                  >
                    {heading}
                  </span>
                ),
              )}
              <span className="sr-only">Actions</span>
            </div>

            {portfolio.positions.map((position) => {
              const synced = Boolean(position.source && position.source !== "manual");
              return (
              <form
                key={position.id}
                className={`${HOLDING_GRID} items-center border-b border-line px-4 py-2 transition-colors hover:bg-surface-2/40`}
                onSubmit={(e) => {
                  e.preventDefault();
                  if (synced) return;
                  void savePosition(position, e.currentTarget);
                }}
              >
                <div className="flex min-w-0 flex-col gap-1">
                  <input
                    name="symbol"
                    aria-label={`${position.symbol} symbol`}
                    defaultValue={position.symbol}
                    disabled={synced}
                    className="field field-sm font-mono font-medium"
                  />
                  {synced ? (
                    <Badge tone="brand">Synced from Robinhood</Badge>
                  ) : null}
                </div>
                <input
                  name="shares"
                  aria-label={`${position.symbol} shares`}
                  defaultValue={position.shares}
                  disabled={synced}
                  className="field field-sm font-mono"
                />
                <input
                  name="cost_basis_per_share"
                  aria-label={`${position.symbol} cost basis per share`}
                  defaultValue={position.cost_basis_per_share}
                  disabled={synced}
                  className="field field-sm font-mono"
                  title={formatMoney(position.cost_basis_per_share)}
                />
                <input
                  name="acquired_date"
                  type="date"
                  aria-label={`${position.symbol} acquired date`}
                  defaultValue={position.acquired_date ?? ""}
                  disabled={synced}
                  className="field field-sm font-mono"
                />
                <div className="flex justify-end gap-1">
                  {synced ? (
                    <span className="text-xs text-subtle">Read-only</span>
                  ) : (
                    <>
                      <Button type="submit" variant="ghost" size="sm">
                        Save
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="text-bear hover:bg-bear-soft hover:text-bear"
                        onClick={() => void removePosition(position.id)}
                      >
                        Delete
                      </Button>
                    </>
                  )}
                </div>
              </form>
              );
            })}

            {portfolio.positions.length === 0 ? (
              <p className="border-b border-line px-4 py-8 text-center text-sm text-subtle">
                No holdings yet — add one below.
              </p>
            ) : null}
          </div>
        </div>

        <form
          onSubmit={addPosition}
          className="grid gap-2 border-t border-line bg-surface-2/40 p-4 sm:grid-cols-[1fr_1fr_1fr_auto]"
        >
          <input
            placeholder="Symbol"
            aria-label="New position symbol"
            value={newSymbol}
            onChange={(e) => setNewSymbol(e.target.value)}
            className="field font-mono"
            required
          />
          <input
            placeholder="Shares"
            aria-label="New position shares"
            value={newShares}
            onChange={(e) => setNewShares(e.target.value)}
            className="field font-mono"
            required
          />
          <input
            placeholder="Cost / share"
            aria-label="New position cost per share"
            value={newCost}
            onChange={(e) => setNewCost(e.target.value)}
            className="field font-mono"
            required
          />
          <Button type="submit" variant="outline">
            Add position
          </Button>
        </form>
      </Card>
    </div>
  );
}
