const EXCHANGES: Record<string, string> = { NSI: "NSE", BSE: "BSE", NMS: "NASDAQ", NGM: "NASDAQ", NCM: "NASDAQ", NYQ: "NYSE" };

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

/** The API writes "not enough data: ticker not found". On the page it is a sentence. */
export function asSentence(text: string) {
  const trimmed = text.trim();
  return trimmed && trimmed[0].toUpperCase() + trimmed.slice(1) + (/[.!?]$/.test(trimmed) ? "" : ".");
}
