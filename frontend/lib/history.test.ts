import { expect, test } from "vitest";
import type { PastView } from "./api";
import { areasOf, pastFiguresOf } from "./history";

const VIEW: PastView = {
  day: "2026-12-20", trend: "negative", growth: "positive", mood: "neutral", mood_is_weak: true, changed: ["price trend", "headline mood"],
  price: 2540, price_date: "2026-12-18", currency: "INR", rsi: 49.76, volatility: 31.55, pe: 17.4895, mood_score: 0.5,
};
const EMPTY = { trend: null, mood: null, changed: [], price: null, price_date: null, currency: null, rsi: null, volatility: null, pe: null, mood_score: null };

test("each area says if it changed and if its evidence is weak", () => {
  expect(areasOf(VIEW)).toEqual([
    { name: "Price trend", direction: "negative", note: "changed" },
    { name: "Business growth", direction: "positive", note: "" },
    { name: "Headline mood", direction: "neutral", note: "changed, weak evidence" },
  ]);
});

test("the figures have their units and the date of the price", () => {
  expect(pastFiguresOf(VIEW).map(({ label, value }) => `${label} ${value}`)).toEqual([
    "Price 2,540.00 INR (18 Dec 2026)", "RSI 49.76", "Volatility 31.55%", "P/E 17.49", "Mood score +0.50",
  ]);
});

test("missing data is left out and never becomes a zero", () => {
  const view = { ...VIEW, ...EMPTY };
  expect(pastFiguresOf(view)).toEqual([]);
  expect(pastFiguresOf({ ...view, mood_score: 0 })).toEqual([{ label: "Mood score", value: "0.00" }]);
  expect(areasOf(view)[2]).toEqual({ name: "Headline mood", direction: null, note: "" });
});
