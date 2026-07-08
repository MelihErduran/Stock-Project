import type {
  AlertsResponse,
  HealthResponse,
  PaperTrade,
  PaperTradesResponse,
  SignalDetailResponse,
  SignalsResponse,
  TechnicalSignalsResponse,
  WatchlistResponse,
} from "@/types/signals";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    cache: "no-store",
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
  });

  if (!response.ok) {
    const body = await response.text();
    throw new Error(body || `Request failed with status ${response.status}`);
  }

  return response.json();
}

export async function fetchHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/health");
}

export async function fetchWatchlist(): Promise<WatchlistResponse> {
  return apiFetch<WatchlistResponse>("/watchlist");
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

export type { HealthResponse } from "@/types/signals";
