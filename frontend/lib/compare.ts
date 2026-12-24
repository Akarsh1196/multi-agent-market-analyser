/** Turns two compared stocks into a table. Python calculated every figure, and nothing here says which one is better. */
import type { ComparedStock } from "./api";
import { formatDay, formatNumber, NO_DATA } from "./format";
import { parseTicker } from "./ticker";

export type Cell = { value: string; note?: string; direction?: string };
export type Row = { label: string; cells: Cell[] };

const AFTER_LOSS = "None, because of a loss";

/** The parts of the address as tickers. null if one of them cannot be a ticker, or if there are more than two. */
export function readTickers(parts: string[] | undefined): string[] | null {
  try {
    const tickers = (parts ?? []).map((part) => parseTicker(decodeURIComponent(part)));
    return tickers.length <= 2 && tickers.every((ticker) => ticker !== null) ? tickers : null;
  } catch {
    return null; // broken encoding
  }
}

export function priceRows(stocks: ComparedStock[]): Row[] {
  const row = (label: string, cell: (price: ComparedStock["price"]) => Cell): Row => ({ label, cells: stocks.map(({ price }) => cell(price)) });
  return [
    row("Change", ({ change }) => ({ value: formatNumber(change, { sign: true, unit: "%" }) })),
    row("Volatility in a year", ({ volatility }) => ({ value: formatNumber(volatility, { unit: "%" }) })),
    row("Biggest fall", (price) =>
      // Without a fall both dates are the same, and then they say nothing.
      ({ value: formatNumber(price.max_drawdown, { sign: true, unit: "%" }), note: price.max_drawdown < 0 ? `${formatDay(price.peak_date)} to ${formatDay(price.low_date)}` : undefined })),
    row("Price trend", ({ trend }) => ({ value: trend ?? NO_DATA, direction: trend ?? undefined })),
  ];
}

export function companyRows(stocks: ComparedStock[]): Row[] {
  type Company = NonNullable<ComparedStock["company"]>;
  const row = (label: string, cell: (company: Company) => Cell): Row => ({ label, cells: stocks.map(({ company }) => (company ? cell(company) : { value: NO_DATA })) });
  const change = (value: number | null, day: string | null, words: string): Cell =>
    ({ value: formatNumber(value, { sign: true, unit: "%" }), note: value !== null && day ? `${words} ${formatDay(day)}` : undefined });
  return [
    row("P/E, last 12 months", (company) => ({ value: company.pe_trailing === null && company.made_loss ? AFTER_LOSS : formatNumber(company.pe_trailing) })),
    row("Price to book", (company) => ({ value: formatNumber(company.price_to_book) })),
    row("Quarterly revenue, change in a year", (company) => change(company.quarter_revenue_growth, company.latest_quarter, "quarter to")),
    row("Yearly revenue, change", (company) => change(company.revenue_growth, company.revenue_year_end, "year to")),
    row("Yearly profit, change", (company) =>
      company.profit_growth === null && company.yearly_loss ? { value: AFTER_LOSS } : change(company.profit_growth, company.profit_year_end, "year to")),
    row("Net margin", (company) => ({ value: formatNumber(company.net_margin, { unit: "%" }) })),
    row("Return on equity", (company) => ({ value: formatNumber(company.return_on_equity, { unit: "%" }) })),
    row("Debt to equity", (company) => ({ value: formatNumber(company.debt_to_equity) })),
  ];
}
