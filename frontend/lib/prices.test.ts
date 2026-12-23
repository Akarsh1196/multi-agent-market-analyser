import { expect, test } from "vitest";
import type { PriceHistory } from "./api";
import { formatDay, formatMoney, formatNumber, isOld } from "./format";
import { firstIndex, joinDays, monthEnds } from "./prices";

const rows = (...dates: string[]) => dates.map((date, index) => ({ date, close: 100 + index }));

test("a range counts back from the last price", () => {
  const days = rows("2025-12-01", "2026-02-27", "2026-03-02", "2026-05-29", "2026-05-31");
  expect(firstIndex(days, 3)).toBe(2); // from 28 February, because 31 February does not exist
  expect([firstIndex(days, 6), firstIndex(days, 12), firstIndex(days, null), firstIndex([], 3)]).toEqual([0, 0, 0, 0]);
});

test("a young stock has prices without averages, and never a made-up one", () => {
  const prices: PriceHistory = {
    currency: "INR", rows: rows("2026-01-30", "2026-02-02", "2026-02-03"), average_50: [{ date: "2026-02-03", value: 101 }],
    average_200: [], source: "Test", fetched_at: "2026-02-03T00:00:00Z",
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
  expect([formatDay("2026-12-18"), formatDay(null), formatDay("soon")]).toEqual(["18 Dec 2026", "no date", "no date"]);
});

test("data is old after more than a day", () => {
  const now = Date.parse("2026-12-20T12:00:00Z");
  expect([isOld("2026-12-19T12:00:00Z", now), isOld("2026-12-19T11:59:00Z", now)]).toEqual([false, true]);
});
