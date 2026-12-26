import { IS_DEMO } from "./demo";
import { watchRequest } from "./server-wait";

/** Talks to our own API (the api/ folder). The browser calls it directly, because the limits count per visitor. */
const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");
const TIMEOUT_MS = 20_000;
// The free server of the demo sleeps after 15 minutes without visitors and needs about a minute to wake up.
const WAKE_MS = 100_000;
const PAUSE_MS = 2_000;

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

/** One time range. Python calculated the figures from its closing prices. */
export type Period = {
  months: number | null; // null: all prices
  first_date: string;
  change: number;
  percent: number | null;
  high: number;
  low: number;
  average: number;
  volume_high: number | null; // without the last day, when the market may still be open
  volume_average: number | null;
};

/** About two years of daily prices, the oldest first. */
export type PriceHistory = {
  currency: string | null;
  rows: { date: string; close: number; volume: number | null }[]; // the API also sends open, high and low
  average_50: Point[]; // empty if the stock is too young
  average_200: Point[];
  periods: Period[]; // a young stock has fewer
  day_change: number | null; // since the trading day before
  day_percent: number | null;
  source: string;
  fetched_at: string;
};

/** What a past live report said. null means that there was not enough data. */
export type PastView = {
  day: string;
  trend: string | null;
  growth: string | null;
  mood: string | null;
  mood_is_weak: boolean;
  changed: string[]; // the areas with another direction than in the report before
  price: number | null;
  price_date: string | null;
  currency: string | null;
  rsi: number | null;
  volatility: number | null;
  pe: number | null;
  mood_score: number | null;
};

/** The newest first. changes says what is different between the two newest. */
export type PastViews = { views: PastView[]; changes: string[] };

/** One of two stocks side by side. null means that there is not enough data. */
export type ComparedStock = {
  ticker: string;
  name: string;
  exchange: string | null;
  price: { currency: string | null; change: number; volatility: number; max_drawdown: number; peak_date: string; low_date: string; trend: string | null };
  company: {
    latest_quarter: string | null;
    made_loss: boolean; // in the last 12 months
    yearly_loss: boolean;
    pe_trailing: number | null;
    price_to_book: number | null;
    quarter_revenue_growth: number | null;
    revenue_growth: number | null;
    revenue_year_end: string | null;
    profit_growth: number | null;
    profit_year_end: string | null;
    net_margin: number | null;
    return_on_equity: number | null;
    debt_to_equity: number | null;
  } | null;
  source: string;
  prices_fetched_at: string;
  company_fetched_at: string;
};

/** Both lines start at 100 on the first day. Only days that both have, at most a year. */
export type ComparedStocks = {
  rows: { date: string; first: number; second: number }[];
  correlation: number | null;
  stocks: [ComparedStock, ComparedStock];
  notes: string[];
};

/** A report that runs in the background. Its messages come from messagesUrl(id). */
export type StartedReport = {
  id: string;
  ticker: string;
  company: string;
  mode: "live" | "replay" | "demo";
  started_at: string;
  reused: boolean;
};

/** status 0 means that there was no answer at all. */
export type Answer<T> = { ok: true; data: T } | { ok: false; status: number; message: string };

/** One request. In the demo it is repeated while the server wakes up. It throws when signal stops it. */
async function ask<T>(path: string, signal: AbortSignal, options: RequestInit = {}): Promise<Answer<T>> {
  if (!IS_DEMO) return askOnce(path, signal, options, TIMEOUT_MS);
  const end = Date.now() + WAKE_MS;
  const stopWatching = watchRequest();
  try {
    while (true) {
      const answer = await askOnce<T>(path, signal, options, end - Date.now());
      if (answer.ok || answer.status !== 0 || Date.now() + PAUSE_MS >= end) return answer;
      await new Promise((resolve) => setTimeout(resolve, PAUSE_MS));
      signal.throwIfAborted();
    }
  } finally {
    stopWatching();
  }
}

async function askOnce<T>(path: string, signal: AbortSignal, options: RequestInit, timeout: number): Promise<Answer<T>> {
  let response: Response;
  let body: unknown;
  try {
    response = await fetch(API_URL + path, {
      ...options,
      signal: AbortSignal.any([signal, AbortSignal.timeout(timeout)]),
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

/** Asks for nothing. It only makes a sleeping server start. */
export function wakeServer(signal: AbortSignal) {
  return ask<{ status: string }>("/api/health", signal);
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

export function getHistory(ticker: string, signal: AbortSignal) {
  return ask<PastViews>(`/api/stocks/${encodeURIComponent(ticker)}/history`, signal);
}

/** pair comes from comparePath(): "TCS.NS/AAPL", with each part encoded for an address. */
export function getComparison(pair: string, signal: AbortSignal) {
  const [first, second] = pair.split("/");
  return ask<ComparedStocks>(`/api/compare?first=${first}&second=${second}`, signal);
}

export function startReport(ticker: string, signal: AbortSignal) {
  const headers = { "Content-Type": "application/json" };
  return ask<StartedReport>("/api/reports", signal, { method: "POST", headers, body: JSON.stringify({ ticker }) });
}

/** Lets a Bull and a Bear argue about a finished report. Its messages come from messagesUrl() too. */
export function startDebate(reportId: string, signal: AbortSignal) {
  return ask<StartedReport>(`/api/reports/${encodeURIComponent(reportId)}/debate`, signal, { method: "POST" });
}

export function messagesUrl(reportId: string) {
  return `${API_URL}/api/reports/${encodeURIComponent(reportId)}/messages`;
}
