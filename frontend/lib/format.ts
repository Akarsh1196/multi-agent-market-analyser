const EXCHANGES: Record<string, string> = { NSI: "NSE", BSE: "BSE", NMS: "NASDAQ", NGM: "NASDAQ", NCM: "NASDAQ", NYQ: "NYSE", ASE: "NYSE American" };

/** Yahoo's own codes mean little to a reader. An unknown code is shown as it is. */
export function exchangeName(code: string) {
  return EXCHANGES[code] ?? code;
}

/** "3 hours ago". The API gives the time at which the data was fetched. */
export function describeAge(time: string, now: number): string {
  const minutes = Math.floor((now - Date.parse(time)) / 60_000);
  if (Number.isNaN(minutes)) return "at an unknown time";
  if (minutes < 1) return "just now";
  const [count, unit] =
    minutes < 60 ? [minutes, "minute"] : minutes < 1440 ? [Math.floor(minutes / 60), "hour"] : [Math.floor(minutes / 1440), "day"];
  return `${count} ${unit}${count === 1 ? "" : "s"} ago`;
}

const DAY = 86_400_000;

/** A new report never uses data older than a day, because the longest cache (company figures) lasts one day. */
export function isOld(time: string, now: number) {
  return now - Date.parse(time) > DAY;
}

/** The API writes "not enough data: ticker not found". On the page it is a sentence. */
export function asSentence(text: string) {
  const trimmed = text.trim();
  return trimmed && trimmed[0].toUpperCase() + trimmed.slice(1) + (/[.!?]$/.test(trimmed) ? "" : ".");
}

export const NO_DATA = "Not enough data";

type NumberStyle = { sign?: boolean; unit?: string };

/** A figure with at most two decimals, or the words "Not enough data". It never guesses. */
export function formatNumber(value: unknown, { sign = false, unit = "" }: NumberStyle = {}): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return NO_DATA;
  const digits = { minimumFractionDigits: 2, maximumFractionDigits: 2 };
  return new Intl.NumberFormat("en-US", { ...digits, signDisplay: sign ? "exceptZero" : "auto" }).format(value) + unit;
}

/** "118.08 billion INR" */
export function formatMoney(value: unknown, currency: unknown): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return NO_DATA;
  const style = { notation: "compact", compactDisplay: "long", maximumFractionDigits: 2 } as const;
  return `${new Intl.NumberFormat("en-US", style).format(value)}${typeof currency === "string" ? ` ${currency}` : ""}`;
}

/** "1.85M", for a place with little room. */
export function formatShort(value: unknown): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return NO_DATA;
  return new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 2 }).format(value);
}

/** "18 Dec 2026". The day is already right for its market, so no time zone may change it. */
export function formatDay(date: unknown): string {
  const time = typeof date === "string" ? Date.parse(`${date}T00:00:00Z`) : NaN;
  if (Number.isNaN(time)) return "no date";
  return new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(time);
}
