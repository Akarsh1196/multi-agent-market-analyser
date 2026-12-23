/** Talks to our own API (the api/ folder). The browser calls it directly, because the limits count per visitor. */
const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");
const TIMEOUT_MS = 20_000;

export type Stock = {
  ticker: string;
  name: string;
  exchange: string | null;
  currency: string | null;
  source: string;
  fetched_at: string;
};

export type Match = { ticker: string; name: string; exchange: string };

/** At most six companies, the best first. is_guess: none of them has the typed words. */
export type Matches = { matches: Match[]; is_guess: boolean };

export type Point = { date: string; value: number };

/** About two years of daily prices, the oldest first. */
export type PriceHistory = {
  currency: string | null;
  rows: { date: string; close: number }[]; // the API also sends open, high, low and volume
  average_50: Point[]; // empty if the stock is too young
  average_200: Point[];
  source: string;
  fetched_at: string;
};

/** A report that runs in the background. Its messages come from messagesUrl(id). */
export type StartedReport = {
  id: string;
  ticker: string;
  company: string;
  mode: "live" | "replay";
  started_at: string;
  reused: boolean;
};

/** status 0 means that there was no answer at all. */
export type Answer<T> = { ok: true; data: T } | { ok: false; status: number; message: string };

async function ask<T>(path: string, signal: AbortSignal, options: RequestInit = {}): Promise<Answer<T>> {
  let response: Response;
  let body: unknown;
  try {
    response = await fetch(API_URL + path, {
      ...options,
      signal: AbortSignal.any([signal, AbortSignal.timeout(TIMEOUT_MS)]),
    });
    body = await response.json();
  } catch (error) {
    if (signal.aborted) throw error; // the visitor left the page, so nobody is waiting
    return { ok: false, status: 0, message: "No answer from the analysis server. It may be starting or switched off." };
  }
  if (response.ok) return { ok: true, data: body as T };
  const detail = (body as { detail?: unknown } | null)?.detail;
  return { ok: false, status: response.status, message: typeof detail === "string" ? detail : "Something went wrong." };
}

export function getStock(ticker: string, signal: AbortSignal) {
  return ask<Stock>(`/api/stocks/${encodeURIComponent(ticker)}`, signal);
}

export function searchStocks(text: string, signal: AbortSignal) {
  return ask<Matches>(`/api/search?q=${encodeURIComponent(text)}`, signal);
}

export function getPrices(ticker: string, signal: AbortSignal) {
  return ask<PriceHistory>(`/api/stocks/${encodeURIComponent(ticker)}/prices`, signal);
}

export function startReport(ticker: string, signal: AbortSignal) {
  const headers = { "Content-Type": "application/json" };
  return ask<StartedReport>("/api/reports", signal, { method: "POST", headers, body: JSON.stringify({ ticker }) });
}

export function messagesUrl(reportId: string) {
  return `${API_URL}/api/reports/${encodeURIComponent(reportId)}/messages`;
}
