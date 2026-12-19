import { apiFetch } from "../api/client";

export interface Instrument {
  instrument_id: string;
  exchange: string;
  trading_symbol: string;
  name: string;
  instrument_type: string;
  tick_size: string;
  is_synthetic: boolean;
}

export interface LiveQuote {
  instrument_id: string;
  timestamp: string;
  last_price: string;
  best_bid?: string | null;
  best_ask?: string | null;
  volume?: string | null;
  source: string;
  is_synthetic: boolean;
}

export interface LiveMarketData {
  available: boolean;
  updated_at?: string;
  stale?: boolean;
  health?: {
    status?: string;
    connected?: boolean;
    fresh?: boolean;
    last_event_age_seconds?: number | null;
    subscriptions?: number;
    error?: string;
  };
  quotes?: Record<string, LiveQuote>;
}

export interface WatchlistItem {
  id: string;
  instrument_id: string;
  created_at: string;
}

export function getLiveMarketData(): Promise<LiveMarketData> {
  return apiFetch<LiveMarketData>("/api/v1/marketdata/live/");
}

export function listMarketInstruments(): Promise<Instrument[]> {
  return apiFetch<Instrument[]>("/api/v1/marketdata/instruments/");
}

export function listWatchlist(): Promise<WatchlistItem[]> {
  return apiFetch<WatchlistItem[]>("/api/v1/marketdata/watchlist/");
}

export function addWatchlist(instrumentId: string): Promise<WatchlistItem> {
  return apiFetch<WatchlistItem>("/api/v1/marketdata/watchlist/", {
    method: "POST",
    body: JSON.stringify({ instrument_id: instrumentId }),
  });
}

export function removeWatchlist(id: string): Promise<void> {
  return apiFetch<void>(`/api/v1/marketdata/watchlist/${id}/`, { method: "DELETE" });
}
