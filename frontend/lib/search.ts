import type { Match, Matches } from "./api";
import { parseTicker } from "./ticker";

export const MIN_LETTERS = 2;
export const MAX_LETTERS = 40; // the same as in tools/search.py

/** Spaces and capital letters make no difference, so they start no new search. */
export function cleanQuery(text: string): string {
  return text.trim().replace(/\s+/g, " ").toLowerCase();
}

/** "TCS.NS" is complete, so it needs no search. "TCS" is not: it may be a part of a name. */
export function fullTicker(text: string): string | null {
  return text.includes(".") ? parseTicker(text) : null;
}

/**
 * What the Enter key does if no suggestion was chosen: open the best match, or null if the visitor has to choose.
 * A guess never opens by itself, because a report on the wrong company would cost one of the few free reports.
 */
export function bestMatch(text: string, { matches, is_guess }: Matches): Match | null {
  const exact = matches.find((match) => match.ticker === parseTicker(text));
  return exact ?? (is_guess ? null : (matches[0] ?? null));
}

/** "ASIANPAINTS.NS" becomes "asianpaints", to look for similar names. */
export function nameFromTicker(ticker: string): string {
  return ticker.split(".")[0].toLowerCase();
}
