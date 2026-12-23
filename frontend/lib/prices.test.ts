import { readFileSync } from "node:fs";
import { expect, test } from "vitest";
import type { Period, PriceHistory } from "./api";
import { formatDay, formatMoney, formatNumber, formatShort, isOld } from "./format";
import { daysOf, findPeriod, joinDays, monthEnds, nameOf } from "./prices";

const rows = (...dates: string[]) => dates.map((date, index) => ({ date, close: 100 + index, volume: null }));
const period = (months: number | null, first_date: string): Period => ({
  months, first_date, change: 0, percent: 0, high: 0, low: 0, average: 0, volume_high: null, volume_average: null,
});

test("a chart shows the days that Python chose for the period", () => {
  const days = rows("2025-12-01", "2026-02-27", "2026-03-02", "2026-05-29");
  expect(daysOf(days, period(3, "2026-03-02")).map((day) => day.date)).toEqual(["2026-03-02", "2026-05-29"]);
  expect(daysOf(days, period(null, "2025-12-01"))).toEqual(days);
});

test("a stock that is too young for a period shows its longest one", () => {
  const [month, all] = [period(1, "2026-02-02"), period(null, "2026-01-30")];
  expect([findPeriod([month, all], 1), findPeriod([month, all], 12), findPeriod([all], null)]).toEqual([month, all, all]);
  expect([month, all, period(9, "")].map((item) => nameOf(item).name)).toEqual(["1 month", "All prices", "9 months"]);
});

test("the names of the periods cover all that Python sends", () => {
  const python = readFileSync(new URL("../../analysis/periods.py", import.meta.url), "utf8");
  const months = /MONTHS = \(([\d, ]+)\)/.exec(python)![1].split(", ").map(Number);
  expect(months.map((number) => nameOf(period(number, "")).label)).toEqual(["1M", "3M", "6M", "1Y"]);
});

test("a young stock has prices without averages, and never a made-up one", () => {
  const prices: PriceHistory = {
    currency: "INR", rows: rows("2026-01-30", "2026-02-02", "2026-02-03"), average_50: [{ date: "2026-02-03", value: 101 }],
    average_200: [], periods: [], day_change: null, day_percent: null, source: "Test", fetched_at: "2026-02-03T00:00:00Z",
  };
  const days = joinDays(prices);
  expect(days.map((day) => [day.average50, day.average200])).toEqual([[null, null], [null, null], [101, null]]);
  expect(monthEnds(days).map((day) => day.date)).toEqual(["2026-02-03", "2026-01-30"]);
});

test("figures are readable, and missing ones say so", () => {
  expect([formatNumber(2540), formatNumber(-0.206, { sign: true, unit: "%" }), formatNumber(9.11, { sign: true, unit: "%" })])
    .toEqual(["2,540.00", "-0.21%", "+9.11%"]);
  for (const missing of [null, undefined, NaN, Infinity, "12"]) expect(formatNumber(missing)).toBe("Not enough data");
  expect([formatMoney(118079995904, "INR"), formatMoney(-2.5e6, null), formatMoney(null, "INR")])
    .toEqual(["118.08 billion INR", "-2.5 million", "Not enough data"]);
  expect([formatShort(1852272), formatShort(null)]).toEqual(["1.85M", "Not enough data"]);
  expect([formatDay("2026-12-18"), formatDay(null), formatDay("soon")]).toEqual(["18 Dec 2026", "no date", "no date"]);
});

test("data is old after more than a day", () => {
  const now = Date.parse("2026-12-20T12:00:00Z");
  expect([isOld("2026-12-19T12:00:00Z", now), isOld("2026-12-19T11:59:00Z", now)]).toEqual([false, true]);
});
