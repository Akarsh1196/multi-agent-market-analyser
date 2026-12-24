import type { Period, Point, PriceHistory } from "./api";

const NAMES = new Map<number | null, { label: string; name: string }>([
  [1, { label: "1M", name: "1 month" }],
  [3, { label: "3M", name: "3 months" }],
  [6, { label: "6M", name: "6 months" }],
  [12, { label: "1Y", name: "1 year" }],
  [null, { label: "All", name: "All prices" }],
]);
export const DEFAULT_MONTHS = 12;

export function nameOf(period: Period) {
  return NAMES.get(period.months) ?? { label: `${period.months}M`, name: `${period.months} months` };
}

/** The chosen period, or the longest one if the stock is too young for it. */
export function findPeriod(periods: Period[], months: number | null): Period {
  return periods.find((period) => period.months === months) ?? periods[periods.length - 1];
}

/** The days of a period. Python says on which day it begins, so the chart and the figures always fit together. */
export function daysOf<T extends { date: string }>(days: T[], period: Period): T[] {
  return days.filter((day) => day.date >= period.first_date);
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
export function monthEnds<T extends { date: string }>(days: T[]): T[] {
  return days.filter((day, index) => day.date.slice(0, 7) !== days[index + 1]?.date.slice(0, 7)).reverse();
}
