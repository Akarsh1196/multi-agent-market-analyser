/** Turns one saved report into words. Python calculated every figure and found every change. */
import type { PastView } from "./api";
import { formatDay, formatNumber } from "./format";

/** The three areas with a direction. The note says if it changed and if the evidence is weak. */
export function areasOf(view: PastView) {
  const area = (name: string, direction: string | null, isWeak = false) => {
    const words = [view.changed.includes(name.toLowerCase()) && "changed", isWeak && direction !== null && "weak evidence"];
    return { name, direction, note: words.filter(Boolean).join(", ") };
  };
  return [area("Price trend", view.trend), area("Business growth", view.growth), area("Headline mood", view.mood, view.mood_is_weak)];
}

/** Only the figures that exist. */
export function pastFiguresOf(view: PastView): { label: string; value: string }[] {
  const price = `${formatNumber(view.price)}${view.currency ? ` ${view.currency}` : ""}`;
  return [
    { known: view.price, label: "Price", value: view.price_date ? `${price} (${formatDay(view.price_date)})` : price },
    { known: view.rsi, label: "RSI", value: formatNumber(view.rsi) },
    { known: view.volatility, label: "Volatility", value: formatNumber(view.volatility, { unit: "%" }) },
    { known: view.pe, label: "P/E", value: formatNumber(view.pe) },
    { known: view.mood_score, label: "Mood score", value: formatNumber(view.mood_score, { sign: true }) },
  ].flatMap(({ known, label, value }) => (known === null ? [] : [{ label, value }]));
}
