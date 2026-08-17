import type {
  AlertsResponse,
  Evidence,
  EvidenceSettingsResponse,
  FeedbackItem,
  HealthResponse,
  PaperTrade,
  PaperTradesResponse,
  SignalDetailResponse,
  SignalsResponse,
  TechnicalSignalsResponse,
  User,
  WatchlistResponse,
} from "@/types/signals";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function buildHeaders(init?: RequestInit): Promise<Headers> {
  const headers = new Headers(init?.headers);
  if (!headers.has("Content-Type") && init?.body) {
    headers.set("Content-Type", "application/json");
  }

  if (typeof window === "undefined") {
    const { cookies } = await import("next/headers");
    const cookieStore = await cookies();
    const session = cookieStore.get("session");
    if (session) {
      headers.set("Cookie", `session=${session.value}`);
    }
  }

  return headers;
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = await buildHeaders(init);
  const response = await fetch(`${API_URL}${path}`, {
    cache: "no-store",
    credentials: "include",
    ...init,
    headers,
  });

  if (!response.ok) {
    const body = await response.text();
    throw new Error(body || `Request failed with status ${response.status}`);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json();
}

export async function fetchHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/health");
}

export async function fetchMe(): Promise<User> {
  return apiFetch<User>("/auth/me");
}

export async function signup(input: {
  email: string;
  password: string;
  name: string;
}): Promise<User> {
  return apiFetch<User>("/auth/signup", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function login(input: {
  email: string;
  password: string;
}): Promise<User> {
  return apiFetch<User>("/auth/login", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function logout(): Promise<void> {
  await apiFetch<void>("/auth/logout", { method: "POST" });
}

export async function completeOnboarding(input: {
  role: "retail_trader" | "educator";
  plan: "free" | "beta" | "creator";
  tickers: string[];
}): Promise<User> {
  return apiFetch<User>("/auth/onboarding", {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export async function fetchWatchlist(): Promise<WatchlistResponse> {
  return apiFetch<WatchlistResponse>("/watchlists");
}

export async function addWatchlistItem(symbol: string) {
  return apiFetch("/watchlists", {
    method: "POST",
    body: JSON.stringify({ symbol }),
  });
}

export async function removeWatchlistItem(id: string): Promise<void> {
  await apiFetch<void>(`/watchlists/${id}`, { method: "DELETE" });
}

export async function fetchSignals(): Promise<SignalsResponse> {
  return apiFetch<SignalsResponse>("/signals");
}

export async function fetchTechnicalSignals(): Promise<TechnicalSignalsResponse> {
  return apiFetch<TechnicalSignalsResponse>("/admin/technical-signals");
}

export async function fetchAlerts(): Promise<AlertsResponse> {
  return apiFetch<AlertsResponse>("/admin/alerts");
}

export async function fetchEvidence(): Promise<Evidence> {
  return apiFetch<Evidence>("/admin/evidence");
}

export async function updateEvidenceSettings(input: {
  active_users?: number;
  revenue_total?: string;
}): Promise<EvidenceSettingsResponse> {
  return apiFetch<EvidenceSettingsResponse>("/admin/evidence/settings", {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export async function createFeedback(input: {
  author_name: string;
  content: string;
}): Promise<FeedbackItem> {
  return apiFetch<FeedbackItem>("/admin/feedback", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function fetchSignalDetail(id: string): Promise<SignalDetailResponse> {
  return apiFetch<SignalDetailResponse>(`/signals/${id}`);
}

export async function fetchPaperTrades(
  status?: "open" | "closed",
): Promise<PaperTradesResponse> {
  const query = status ? `?status=${status}` : "";
  return apiFetch<PaperTradesResponse>(`/paper-trades${query}`);
}

export async function createPaperTrade(input: {
  signal_run_id: string;
  entry_price?: string;
}): Promise<PaperTrade> {
  return apiFetch<PaperTrade>("/paper-trades", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function closePaperTrade(input: {
  trade_id: string;
  exit_price?: string;
}): Promise<PaperTrade> {
  const body =
    input.exit_price !== undefined ? { exit_price: input.exit_price } : {};
  return apiFetch<PaperTrade>(`/paper-trades/${input.trade_id}/close`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

// ---------------------------------------------------------------------------
// SignalOS v3 — portfolio evaluator API

import type {
  V3BulkPositionsResponse,
  V3DemoResponse,
  V3DigestFailure,
  V3DigestPreview,
  V3Entitlements,
  V3PortfolioDetail,
  V3PortfolioSummary,
  V3Position,
  V3PositionDetail,
  V3PositionHistory,
  V3RefreshAccepted,
  V3SnapshotDetail,
  V3SnapshotStatus,
  V3SnapshotSummary,
  V3WowCompare,
} from "@/types/v3";
import type { BrokerConnection, BrokerLot } from "@/types/v3";

export async function completeV3Onboarding(input: {
  role: "retail_trader" | "long_term_holder" | "investment_club";
  plan: "free" | "personal" | "investor" | "beta" | "creator";
}): Promise<User> {
  return apiFetch<User>("/auth/onboarding/v3", {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export async function fetchV3Entitlements(): Promise<V3Entitlements> {
  return apiFetch<V3Entitlements>("/v3/me/entitlements");
}

export async function fetchV3Demo(): Promise<V3DemoResponse> {
  const response = await fetch(`${API_URL}/v3/demo`, {
    cache: "no-store",
    credentials: "omit",
  });
  if (!response.ok) {
    const body = await response.text();
    throw new Error(body || `Request failed with status ${response.status}`);
  }
  return response.json();
}

export async function fetchV3Portfolios(): Promise<V3PortfolioSummary[]> {
  return apiFetch<V3PortfolioSummary[]>("/v3/portfolios");
}

export async function createV3Portfolio(input: {
  name: string;
  timezone: string;
  weight_preset?: string;
  email_digest_enabled?: boolean;
  email_digest_hour?: number;
}): Promise<V3PortfolioDetail> {
  return apiFetch<V3PortfolioDetail>("/v3/portfolios", {
    method: "POST",
    body: JSON.stringify({
      weight_preset: "balanced",
      email_digest_enabled: false,
      email_digest_hour: 8,
      ...input,
    }),
  });
}

export async function fetchV3Portfolio(
  portfolioId: string,
): Promise<V3PortfolioDetail> {
  return apiFetch<V3PortfolioDetail>(`/v3/portfolios/${portfolioId}`);
}

export async function updateV3Portfolio(
  portfolioId: string,
  input: {
    name: string;
    timezone: string;
    weight_preset: string;
    email_digest_enabled: boolean;
    email_digest_hour: number;
  },
): Promise<V3PortfolioDetail> {
  return apiFetch<V3PortfolioDetail>(`/v3/portfolios/${portfolioId}`, {
    method: "PUT",
    body: JSON.stringify(input),
  });
}

export async function createV3Position(
  portfolioId: string,
  input: {
    symbol: string;
    shares: string | number;
    cost_basis_per_share: string | number;
    acquired_date?: string | null;
  },
): Promise<V3Position> {
  return apiFetch<V3Position>(`/v3/portfolios/${portfolioId}/positions`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function updateV3Position(
  portfolioId: string,
  positionId: string,
  input: {
    symbol: string;
    shares: string | number;
    cost_basis_per_share: string | number;
    acquired_date?: string | null;
  },
): Promise<V3Position> {
  return apiFetch<V3Position>(
    `/v3/portfolios/${portfolioId}/positions/${positionId}`,
    {
      method: "PUT",
      body: JSON.stringify(input),
    },
  );
}

export async function deleteV3Position(
  portfolioId: string,
  positionId: string,
): Promise<void> {
  await apiFetch<void>(
    `/v3/portfolios/${portfolioId}/positions/${positionId}`,
    { method: "DELETE" },
  );
}

export async function bulkUpsertV3Positions(
  portfolioId: string,
  input: {
    mode: "merge" | "replace";
    positions: Array<{
      symbol: string;
      shares: string | number;
      cost_basis_per_share: string | number;
      acquired_date?: string | null;
    }>;
  },
): Promise<V3BulkPositionsResponse> {
  return apiFetch<V3BulkPositionsResponse>(
    `/v3/portfolios/${portfolioId}/positions/bulk`,
    {
      method: "POST",
      body: JSON.stringify(input),
    },
  );
}

export async function bulkUploadV3Csv(
  portfolioId: string,
  file: File,
  mode: "merge" | "replace" = "merge",
): Promise<V3BulkPositionsResponse> {
  const headers = await buildHeaders();
  headers.delete("Content-Type");
  const form = new FormData();
  form.append("file", file);
  form.append("mode", mode);
  const response = await fetch(
    `${API_URL}/v3/portfolios/${portfolioId}/positions/bulk`,
    {
      method: "POST",
      credentials: "include",
      cache: "no-store",
      headers,
      body: form,
    },
  );
  if (!response.ok) {
    const body = await response.text();
    throw new Error(body || `Request failed with status ${response.status}`);
  }
  return response.json();
}

export async function fetchV3LatestSnapshot(
  portfolioId: string,
): Promise<V3SnapshotDetail> {
  return apiFetch<V3SnapshotDetail>(
    `/v3/portfolios/${portfolioId}/snapshots/latest`,
  );
}

export async function fetchV3Snapshots(
  portfolioId: string,
  limit = 30,
): Promise<V3SnapshotSummary[]> {
  return apiFetch<V3SnapshotSummary[]>(
    `/v3/portfolios/${portfolioId}/snapshots?limit=${limit}`,
  );
}

export async function fetchV3Snapshot(
  portfolioId: string,
  snapshotId: string,
): Promise<V3SnapshotDetail> {
  return apiFetch<V3SnapshotDetail>(
    `/v3/portfolios/${portfolioId}/snapshots/${snapshotId}`,
  );
}

export async function refreshV3Portfolio(
  portfolioId: string,
): Promise<V3RefreshAccepted> {
  return apiFetch<V3RefreshAccepted>(`/v3/portfolios/${portfolioId}/refresh`, {
    method: "POST",
  });
}

export async function fetchV3SnapshotStatus(
  snapshotId: string,
): Promise<V3SnapshotStatus> {
  return apiFetch<V3SnapshotStatus>(`/v3/snapshots/${snapshotId}/status`);
}

export async function cancelV3Snapshot(
  snapshotId: string,
): Promise<V3SnapshotStatus> {
  return apiFetch<V3SnapshotStatus>(`/v3/snapshots/${snapshotId}/cancel`, {
    method: "POST",
  });
}

export async function fetchV3PositionDetail(
  positionId: string,
): Promise<V3PositionDetail> {
  return apiFetch<V3PositionDetail>(`/v3/positions/${positionId}`);
}

export async function fetchV3PositionHistory(
  positionId: string,
  days = 30,
): Promise<V3PositionHistory> {
  return apiFetch<V3PositionHistory>(
    `/v3/positions/${positionId}/history?days=${days}`,
  );
}

export async function fetchV3DigestPreview(
  portfolioId: string,
): Promise<V3DigestPreview> {
  return apiFetch<V3DigestPreview>(
    `/v3/portfolios/${portfolioId}/digest/preview`,
  );
}

export async function fetchV3DigestFailures(): Promise<V3DigestFailure[]> {
  const data = await apiFetch<{ items: V3DigestFailure[] }>(
    "/v3/digest-failures",
  );
  return data.items;
}

export async function fetchV3WeekOverWeek(
  portfolioId: string,
): Promise<V3WowCompare> {
  return apiFetch<V3WowCompare>(
    `/v3/portfolios/${portfolioId}/week-over-week`,
  );
}

export async function downloadV3BriefPdf(portfolioId: string): Promise<void> {
  const headers = await buildHeaders();
  headers.delete("Content-Type");
  const response = await fetch(
    `${API_URL}/v3/portfolios/${portfolioId}/brief.pdf`,
    {
      credentials: "include",
      cache: "no-store",
      headers,
    },
  );
  if (!response.ok) {
    const body = await response.text();
    throw new Error(body || `Request failed with status ${response.status}`);
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  const disposition = response.headers.get("Content-Disposition") || "";
  const match = /filename="([^"]+)"/.exec(disposition);
  anchor.href = url;
  anchor.download = match?.[1] ?? "signalos-brief.pdf";
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export async function openStripeBillingPortal(
  returnUrl?: string,
): Promise<string> {
  const data = await apiFetch<{ url: string }>("/v3/billing/portal", {
    method: "POST",
    body: JSON.stringify({
      return_url: returnUrl ?? `${window.location.origin}/v3/dashboard`,
    }),
  });
  return data.url;
}

export async function startRobinhoodLink(
  redirectUri?: string,
): Promise<{ portal_url: string; connection_id: string }> {
  return apiFetch<{ portal_url: string; connection_id: string }>(
    "/v3/brokers/robinhood/link",
    {
      method: "POST",
      body: JSON.stringify({
        redirect_uri:
          redirectUri ?? `${window.location.origin}/v3/brokers/callback`,
      }),
    },
  );
}

export async function fetchBrokerConnections(): Promise<BrokerConnection[]> {
  const data = await apiFetch<{ items: BrokerConnection[] }>(
    "/v3/brokers/connections",
  );
  return data.items;
}

export async function syncBrokerConnection(
  connectionId: string,
): Promise<{ status: string; job_id: string | null; connection_id: string }> {
  return apiFetch(`/v3/brokers/connections/${connectionId}/sync`, {
    method: "POST",
  });
}

export async function disconnectBroker(connectionId: string): Promise<void> {
  await apiFetch<void>(`/v3/brokers/connections/${connectionId}`, {
    method: "DELETE",
  });
}

export async function fetchPositionLots(
  portfolioId: string,
  positionId: string,
): Promise<BrokerLot[]> {
  const data = await apiFetch<{ items: BrokerLot[] }>(
    `/v3/portfolios/${portfolioId}/positions/${positionId}/lots`,
  );
  return data.items;
}

export type { HealthResponse } from "@/types/signals";
export type { BrokerConnection, BrokerLot };