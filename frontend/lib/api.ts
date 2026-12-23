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

/** status 0 means that there was no answer at all. */
export type Answer<T> = { ok: true; data: T } | { ok: false; status: number; message: string };

async function get<T>(path: string, signal: AbortSignal): Promise<Answer<T>> {
  let response: Response;
  let body: unknown;
  try {
    response = await fetch(API_URL + path, { signal: AbortSignal.any([signal, AbortSignal.timeout(TIMEOUT_MS)]) });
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
  return get<Stock>(`/api/stocks/${encodeURIComponent(ticker)}`, signal);
}
