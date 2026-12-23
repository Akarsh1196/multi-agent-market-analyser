import type { Point, PriceHistory } from "./api";

export const RANGES = [
  { label: "3M", name: "3 months", months: 3 },
  { label: "6M", name: "6 months", months: 6 },
  { label: "1Y", name: "1 year", months: 12 },
  { label: "All", name: "All prices", months: null },
] as const;

export type Range = (typeof RANGES)[number];

/** The position of the first price that belongs to the range. It counts back from the last price, not from today. */
export function firstIndex(rows: { date: string }[], months: number | null): number {
  if (months === null || rows.length === 0) return 0;
  const start = new Date(`${rows[rows.length - 1].date}T00:00:00Z`);
  const day = start.getUTCDate();
  start.setUTCMonth(start.getUTCMonth() - months);
  if (start.getUTCDate() !== day) start.setUTCDate(0); // 31 May minus 3 months is the end of February, not 3 March
  const text = start.toISOString().slice(0, 10);
  return Math.max(0, rows.findIndex((row) => row.date >= text));
}

export type DayValues = { date: string; close: number; average50: number | null; average200: number | null };

/** The three lines day by day, so the page can say in numbers what the chart shows. */
export function joinDays(prices: PriceHistory): DayValues[] {
  const byDate = (points: Point[]) => new Map(points.map((point) => [point.date, point.value]));
  const average50 = byDate(prices.average_50);
  const average200 = byDate(prices.average_200);
  return prices.rows.map(({ date, close }) => ({
    date, close, average50: average50.get(date) ?? null, average200: average200.get(date) ?? null,
  }));
}

/** The last trading day of each month, the newest first. */
export function monthEnds(days: DayValues[]): DayValues[] {
  return days.filter((day, index) => day.date.slice(0, 7) !== days[index + 1]?.date.slice(0, 7)).reverse();
}
