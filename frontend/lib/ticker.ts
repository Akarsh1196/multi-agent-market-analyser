/** The same rule as TICKER_PATTERN in tools/ticker.py. A test compares the two. */
export const TICKER_PATTERN = /^[A-Z0-9][A-Z0-9&-]{0,19}(\.[A-Z]{1,3})?$/;

/** "  tcs.ns " becomes "TCS.NS". Null if it cannot be a ticker, so nothing strange reaches the API or the page. */
export function parseTicker(text: string): string | null {
  const ticker = text.trim().toUpperCase();
  return TICKER_PATTERN.test(ticker) ? ticker : null;
}

/** The address of a stock's page. "M&M.NS" needs its "&" encoded. */
export function stockPath(ticker: string): `/stock/${string}` {
  return `/stock/${encodeURIComponent(ticker)}`;
}

/** The address that compares these stocks. With fewer than two, the page asks for the missing ones. */
export function comparePath(...tickers: string[]): `/compare${string}` {
  return `/compare${tickers.map((ticker) => `/${encodeURIComponent(ticker)}`).join("")}`;
}

/** Reads the ticker back from the address, which anybody can type. */
export function tickerFromPath(segment: string): string | null {
  try {
    return parseTicker(decodeURIComponent(segment));
  } catch {
    return null; // broken encoding, such as "%E0%A4%A"
  }
}
