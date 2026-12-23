import { readFileSync } from "node:fs";
import { expect, test } from "vitest";
import { ANALYSTS } from "./agents";
import { countLabels, figuresOf, headlinesOf, readComparison, safeUrl, sectionsOf, themesOf, tilesOf } from "./details";

const python = (path: string) => readFileSync(new URL(`../../${path}`, import.meta.url), "utf8");

test("every field that a panel reads is written by Python", () => {
  const sources = python("analysis/technical.py") + python("analysis/fundamentals.py") + python("analysis/risk.py")
    + python("analysis/sentiment.py") + python("tools/news.py");
  const read = new Set<string>();
  const spy = (): Record<string, unknown> => new Proxy({}, {
    get(_, name) {
      if (typeof name !== "string") return undefined;
      read.add(name);
      return ["revenue", "net_income", "counts"].includes(name) ? spy() : undefined;
    },
  });
  for (const { id } of ANALYSTS) expect(figuresOf(id, spy()).length).toBeGreaterThan(1);
  expect(tilesOf(Object.fromEntries(ANALYSTS.map(({ id }) => [id, spy()])))).toHaveLength(4);
  expect(read.size).toBeGreaterThan(40);
  const labels = ["positive", "neutral", "negative"]; // the names of FinBERT's own labels
  expect([...read].filter((name) => !labels.includes(name) && !sources.includes(`"${name}"`))).toEqual([]);
});

test("missing figures say so, and a loss is not a gap", () => {
  const young = figuresOf("technical", { currency: "INR", close: 100, last_date: "2026-12-18", average_50: null });
  expect(young[0]).toEqual({ label: "Closing price", value: "100.00 INR", note: "on 18 Dec 2026" });
  expect(young[1]).toEqual({ label: "50-day average", value: "Not enough data", note: undefined });
  expect(figuresOf("fundamentals", { made_loss: true, pe_trailing: null })[0].value).toBe("None, because of a loss");
  expect(figuresOf("fundamentals", { made_loss: false, pe_trailing: null })[0].value).toBe("Not enough data");
  expect(figuresOf("fundamentals", { currency: "JPY", revenue: { latest: 12.5e12, one_year: -3, year_end: "2026-03-31" } })[5])
    .toEqual({ label: "Revenue", value: "12.5 trillion JPY", note: "year to 31 Mar 2026" });
  const afterLoss = figuresOf("fundamentals", { currency: "JPY", net_income: { latest: -3e11, one_year: null }, revenue: { latest: 5, one_year: null } });
  expect([afterLoss[6].value, afterLoss[8].value]).toEqual(["Not enough data", "None, because of a loss"]);
  for (const nothing of [null, undefined, "text", []]) expect(figuresOf("risk", nothing)).toEqual([]);
});

test("a tile shows the same figure as the panel, and never invents one", () => {
  const data = {
    technical: { rsi: 49.76, rsi_zone: "neutral" }, fundamentals: { pe_trailing: 17.4895, pe_forward: 15.81 },
    risk: { volatility: 31.55, market_volatility: 14.72, market_name: "Nifty 50" },
    sentiment: { average: 0.52, overall: "positive", headlines: [{}] },
  };
  expect(tilesOf(data).map((tile) => [tile.value, tile.note])).toEqual([
    ["49.76", "neutral"], ["17.49", "15.81 on expected profit"], ["31.55%", "Nifty 50: 14.72%"], ["+0.52", "1 headline"],
  ]);
  expect(tilesOf(data)[2].meter).toMatchObject({ value: 31.55, min: 0, ticks: [14.72] });
  for (const nothing of [{}, { technical: null, risk: "text" }]) {
    expect(tilesOf(nothing).map((tile) => [tile.value, tile.note, tile.meter])).toEqual(Array(4).fill(["Not enough data", "", null]));
  }
  const loss = tilesOf({ fundamentals: { made_loss: true, pe_trailing: null, pe_forward: -4 } })[1];
  expect([loss.value, loss.note, loss.meter]).toEqual(["None", "because of a loss", null]);
});

test("headlines are counted by their label", () => {
  const list = headlinesOf({ headlines: [{ label: "positive" }, { label: "negative" }, { label: "positive" }, {}] });
  expect(countLabels(list).map((item) => item.count)).toEqual([2, 0, 1]);
});

test("only normal web links are kept", () => {
  expect(safeUrl("https://example.com/a?b=1")).toBe("https://example.com/a?b=1");
  for (const bad of ["javascript:alert(1)", " JavaScript:alert(1)", "data:text/html,x", "//example.com", "", null, 5]) {
    expect(safeUrl(bad)).toBeNull();
  }
});

test("headlines keep the number that the agent uses", () => {
  const list = headlinesOf({ headlines: [{ title: "One" }, { title: "Two", date: "2026-12-01", label: "positive", confidence: 0.934, bad_parts: ["slow", 3] }] });
  expect(list.map((item) => [item.number, item.title, item.date])).toEqual([[1, "One", "no date"], [2, "Two", "1 Dec 2026"]]);
  expect(list[0].label).toBeUndefined();
  expect([list[1].label, list[1].confidence, list[1].badParts]).toEqual(["positive", "93%", ["slow"]]);
  expect(headlinesOf(null)).toEqual([]);
});

test("an answer is split into its parts", () => {
  expect(sectionsOf({ overview: "All.", trend: "Up.", themes: [] })).toEqual([{ name: "Trend", content: "Up." }]);
  expect(themesOf({ themes: [{ title: "AI", explanation: "Text.", headline_numbers: [1, "2", 3] }, null] }))
    .toEqual([{ title: "AI", explanation: "Text.", headlineNumbers: [1, 3] }]);
  expect([sectionsOf(null), themesOf({})]).toEqual([[], []]);
});

const SUMMARY = [
  "They agree: no areas with the same clear direction",
  "They agree: positive (price trend, headline mood)",
  "They disagree: positive (price trend) but negative (headline mood)",
  "Something new",
];

test("the comparison of Python is read, and unknown lines are still shown", () => {
  const { signals, summary } = readComparison([
    "Business growth: mixed (last full year: revenue rose; the yearly rise (in profit) was slower)",
    "Headline mood: not enough data (2 headlines, the newest is 332 days old), weak evidence",
    ...SUMMARY,
  ]);
  expect(signals).toEqual([
    { area: "Business growth", direction: "mixed", detail: "last full year: revenue rose; the yearly rise (in profit) was slower", isWeak: false },
    { area: "Headline mood", direction: "not enough data", detail: "2 headlines, the newest is 332 days old", isWeak: true },
  ]);
  expect(summary).toEqual(SUMMARY);
});
