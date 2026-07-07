import type {
  HealthResponse,
  SignalDetailResponse,
  SignalsResponse,
  TechnicalSignalsResponse,
  WatchlistResponse,
} from "@/types/signals";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function apiFetch<T>(path: string): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, { cache: "no-store" });

  if (!response.ok) {
    throw new Error(`Request failed with status ${response.status}`);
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

export async function fetchSignalDetail(id: string): Promise<SignalDetailResponse> {
  return apiFetch<SignalDetailResponse>(`/signals/${id}`);
}

export type { HealthResponse } from "@/types/signals";
