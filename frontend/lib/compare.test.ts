import { expect, test } from "vitest";
import type { ComparedStock } from "./api";
import { companyRows, priceRows, readTickers } from "./compare";
import { comparePath } from "./ticker";

const STOCK: ComparedStock = {
  ticker: "TCS.NS", name: "Tata", exchange: "NSI", source: "Yahoo", prices_fetched_at: "", company_fetched_at: "",
  price: { currency: "INR", change: -19.45, volatility: 31.58, max_drawdown: -38.46, peak_date: "2025-12-22", low_date: "2026-07-01", trend: "mixed" },
  company: {
    latest_quarter: "2026-09-30", made_loss: false, yearly_loss: false, pe_trailing: 17.52, price_to_book: 7.6, quarter_revenue_growth: 11.2, revenue_growth: 4.58,
    revenue_year_end: "2026-03-31", profit_growth: 1.35, profit_year_end: "2026-03-31", net_margin: 18.22, return_on_equity: 45.57, debt_to_equity: 0.1,
  },
};
const cellsOf = (rows: ReturnType<typeof priceRows>, label: string) => rows.find((row) => row.label === label)!.cells;

test("the address holds none, one or two tickers and survives a round trip", () => {
  for (const tickers of [[], ["TCS.NS"], ["M&M.NS", "AAPL"]]) {
    expect(readTickers(comparePath(...tickers).split("/").slice(2))).toEqual(tickers);
  }
  expect(readTickers(undefined)).toEqual([]);
  expect(readTickers(["tcs.ns", "aapl"])).toEqual(["TCS.NS", "AAPL"]);
});

test("a strange address is refused", () => {
  for (const parts of [["A", "B", "C"], ["%3Cscript%3E"], ["A", "%E0%A4%A"], ["A", ""]]) expect(readTickers(parts)).toBeNull();
});

test("the figures keep the order of the two stocks", () => {
  const other = { ...STOCK, price: { ...STOCK.price, change: 20.9, max_drawdown: 0, trend: null } };
  const rows = priceRows([STOCK, other]);
  expect(cellsOf(rows, "Change").map((cell) => cell.value)).toEqual(["-19.45%", "+20.90%"]);
  expect(cellsOf(rows, "Biggest fall")).toEqual([{ value: "-38.46%", note: "22 Dec 2025 to 1 Jul 2026" }, { value: "0.00%", note: undefined }]);
  expect(cellsOf(rows, "Price trend")).toEqual([{ value: "mixed", direction: "mixed" }, { value: "Not enough data", direction: undefined }]);
});

test("a loss and missing figures are said in words", () => {
  const loss = { ...STOCK, company: { ...STOCK.company!, made_loss: true, yearly_loss: true, pe_trailing: null, profit_growth: null, revenue_growth: null } };
  const rows = companyRows([loss, { ...STOCK, company: null }]);
  expect(cellsOf(rows, "P/E, last 12 months").map((cell) => cell.value)).toEqual(["None, because of a loss", "Not enough data"]);
  expect(cellsOf(rows, "Yearly profit, change")[0]).toEqual({ value: "None, because of a loss" });
  expect(cellsOf(rows, "Yearly revenue, change")[0]).toEqual({ value: "Not enough data", note: undefined });
  expect(cellsOf(companyRows([STOCK]), "Yearly revenue, change")[0]).toEqual({ value: "+4.58%", note: "year to 31 Mar 2026" });
  expect(rows.every((row) => row.cells[1].value === "Not enough data")).toBe(true);
});
