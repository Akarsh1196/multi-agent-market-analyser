/** Turns the last message of a report into what the panels show. Every number in it was calculated by Python. */
import type { AnalystId } from "./agents";
import { formatDay, formatMoney, formatNumber } from "./format";

type Fields = Record<string, unknown>;

export type Figure = { label: string; value: string; note?: string };
export type Headline = {
  number: number;
  title: string;
  date: string;
  publisher: string;
  url: string | null;
  label?: string; // the rest only from FinBERT
  confidence?: string;
  badParts?: string[];
};
export type Theme = { title: string; explanation: string; headlineNumbers: number[] };

function isObject(value: unknown): value is Fields {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

const objects = (value: unknown) => (Array.isArray(value) ? value.filter(isObject) : []);
const text = (value: unknown) => (typeof value === "string" ? value : "");
const known = (value: unknown) => typeof value === "number" && Number.isFinite(value);
const percent = (value: unknown) => formatNumber(value, { unit: "%" });
const change = (value: unknown) => formatNumber(value, { sign: true, unit: "%" });
/** A note only makes sense next to a figure that exists. */
const note = (value: unknown, words: string) => (known(value) ? words : undefined);

const AFTER_LOSS = "None, because of a loss";

function technical(data: Fields): Figure[] {
  const { currency } = data;
  const price = (value: unknown) => (known(value) ? `${formatNumber(value)}${text(currency) && ` ${currency}`}` : formatNumber(value));
  const away = (value: unknown) => note(value, `the price is ${change(value)} from it`);
  return [
    { label: "Closing price", value: price(data.close), note: `on ${formatDay(data.last_date)}` },
    { label: "50-day average", value: price(data.average_50), note: away(data.percent_from_average_50) },
    { label: "200-day average", value: price(data.average_200), note: away(data.percent_from_average_200) },
    { label: "RSI (0 to 100)", value: formatNumber(data.rsi), note: text(data.rsi_zone) || undefined },
    { label: "Support", value: price(data.support), note: note(data.support_percent_from_close, `${change(data.support_percent_from_close)} from the price`) },
    { label: "Resistance", value: price(data.resistance), note: note(data.resistance_percent_from_close, `${change(data.resistance_percent_from_close)} from the price`) },
  ];
}

function fundamentals(data: Fields): Figure[] {
  const { currency } = data;
  // After a loss there is no P/E and no useful change in percent. That is a fact, not a gap in the data.
  const ratio = (value: unknown) => (!known(value) && data.made_loss === true ? AFTER_LOSS : formatNumber(value));
  const yearly = (label: string, value: unknown): Figure[] => {
    const years = isObject(value) ? value : {};
    const average = note(years.per_year, `${change(years.per_year)} a year over ${years.years} years`);
    return [
      { label, value: formatMoney(years.latest, currency), note: known(years.latest) ? `year to ${formatDay(years.year_end)}` : undefined },
      { label: `${label}, change in a year`, value: !known(years.one_year) && Number(years.latest) < 0 ? AFTER_LOSS : change(years.one_year), note: average },
    ];
  };
  const quarter = `quarter to ${formatDay(data.latest_quarter)}, against a year before`;
  return [
    { label: "P/E, last 12 months", value: ratio(data.pe_trailing) },
    { label: "P/E, expected profit", value: formatNumber(data.pe_forward), note: note(data.pe_forward, "an estimate of analysts") },
    { label: "Price to book", value: formatNumber(data.price_to_book) },
    { label: "Quarterly revenue, change", value: change(data.quarter_revenue_growth), note: note(data.quarter_revenue_growth, quarter) },
    { label: "Quarterly profit per share, change", value: change(data.quarter_eps_growth), note: note(data.quarter_eps_growth, quarter) },
    ...yearly("Revenue", data.revenue),
    ...yearly("Net profit", data.net_income),
    { label: "Total debt", value: formatMoney(data.total_debt, currency) },
    { label: "Total cash", value: formatMoney(data.total_cash, currency) },
    { label: "Debt to equity", value: formatNumber(data.debt_to_equity) },
    { label: "Gross margin", value: percent(data.gross_margin) },
    { label: "Operating margin", value: percent(data.operating_margin) },
    { label: "Net margin", value: percent(data.net_margin) },
    { label: "Return on equity", value: percent(data.return_on_equity) },
  ];
}

function risk(data: Fields): Figure[] {
  const market = text(data.market_name) || "the market";
  return [
    { label: "Volatility in a year", value: percent(data.volatility), note: note(data.market_volatility, `${market}: ${percent(data.market_volatility)}`) },
    { label: "Biggest fall", value: change(data.max_drawdown), note: `${formatDay(data.peak_date)} to ${formatDay(data.low_date)}` },
    { label: `${market}, same dates`, value: change(data.market_change_same_dates) },
    { label: "From the highest price", value: change(data.percent_from_peak), note: `on ${formatDay(data.last_date)}` },
    { label: "Beta", value: formatNumber(data.beta), note: note(data.beta, `against ${market}`) },
    { label: "Correlation (-1 to 1)", value: formatNumber(data.correlation), note: note(data.correlation, `with ${market}`) },
  ];
}

function sentiment(data: Fields): Figure[] {
  const counts = isObject(data.counts) ? data.counts : {};
  const count = (value: unknown) => (known(value) ? String(value) : formatNumber(value));
  return [
    { label: "Average score (-1 to 1)", value: formatNumber(data.average, { sign: true }), note: text(data.overall) || undefined },
    { label: "Positive headlines", value: count(counts.positive) },
    { label: "Neutral headlines", value: count(counts.neutral) },
    { label: "Negative headlines", value: count(counts.negative) },
    { label: "Not scored", value: count(data.skipped), note: "the title does not name the company" },
  ];
}

function news(data: Fields): Figure[] {
  const count = (value: unknown) => (known(value) ? String(value) : formatNumber(value));
  return [
    { label: "Headlines found", value: count(data.found) },
    { label: "About this company", value: count(data.related) },
  ];
}

export type TileData = {
  label: string;
  by: string;
  value: string;
  note: string;
  direction?: string;
  /** Where the figure stands. Ticks are other values on the same line, such as the market. */
  meter: { value: number; min: number; max: number; ticks: number[]; isBar?: boolean } | null;
};

/** The four figures of the overview. The panels of the agents have all the others. */
export function tilesOf(data: Fields): TileData[] {
  const part = (name: AnalystId) => (isObject(data[name]) ? data[name] : {});
  const { rsi, rsi_zone } = part("technical");
  const { pe_trailing: pe, pe_forward: expected, made_loss } = part("fundamentals");
  const { volatility, market_volatility: market, market_name } = part("risk");
  const { average: mood, overall, headlines } = part("sentiment");
  const bar = (value: unknown, other: unknown) => {
    if (!known(value)) return null;
    const ticks = [Number(other)].filter((tick) => tick > 0);
    return { value: Number(value), min: 0, max: Math.max(Number(value), ...ticks) * 1.1, ticks, isBar: true };
  };
  return [
    {
      label: "RSI, 14 days", by: "Maths", value: formatNumber(rsi), note: text(rsi_zone),
      meter: known(rsi) ? { value: Number(rsi), min: 0, max: 100, ticks: [30, 70] } : null,
    },
    {
      label: "P/E ratio", by: "Maths", value: !known(pe) && made_loss === true ? "None" : formatNumber(pe),
      note: !known(pe) && made_loss === true ? "because of a loss" : known(expected) ? `${formatNumber(expected)} on expected profit` : "",
      meter: bar(pe, expected),
    },
    {
      label: "Volatility", by: "Maths", value: percent(volatility),
      note: known(market) ? `${text(market_name) || "The market"}: ${percent(market)}` : "", meter: bar(volatility, market),
    },
    {
      label: "Headline mood", by: "FinBERT", value: formatNumber(mood, { sign: true }), direction: text(overall) || undefined,
      note: Array.isArray(headlines) ? `${headlines.length} headline${headlines.length === 1 ? "" : "s"}` : "",
      meter: known(mood) ? { value: Number(mood), min: -1, max: 1, ticks: [0] } : null,
    },
  ];
}

const FIGURES: Record<AnalystId, (data: Fields) => Figure[]> = { technical, fundamentals, risk, sentiment, news };

/** The calculated figures of one agent. They also exist if the text of the agent was rejected. */
export function figuresOf(id: AnalystId, data: unknown): Figure[] {
  return isObject(data) ? FIGURES[id](data) : [];
}

/** Links come from outside, so only normal web addresses are kept. "javascript:..." would run in our page. */
export function safeUrl(value: unknown): string | null {
  try {
    const url = new URL(String(value));
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : null;
  } catch {
    return null; // not an address
  }
}

/** News and Sentiment number their own lists, so number 3 can be another headline in the other panel. */
export function headlinesOf(data: unknown): Headline[] {
  return objects(isObject(data) ? data.headlines : null).map((item, index) => ({
    number: index + 1,
    title: text(item.title),
    date: formatDay(item.date),
    publisher: text(item.publisher),
    url: safeUrl(item.url),
    ...(text(item.label) && {
      label: text(item.label),
      confidence: known(item.confidence) ? `${Math.round(Number(item.confidence) * 100)}%` : undefined,
      badParts: Array.isArray(item.bad_parts) ? item.bad_parts.filter((part) => typeof part === "string") : [],
    }),
  }));
}

/** How many headlines have each of FinBERT's labels. */
export function countLabels(headlines: Headline[]) {
  return ["positive", "neutral", "negative"].map((label) => ({ label, count: headlines.filter((item) => item.label === label).length }));
}

export function themesOf(output: unknown): Theme[] {
  return objects(isObject(output) ? output.themes : null).map((theme) => ({
    title: text(theme.title),
    explanation: text(theme.explanation),
    headlineNumbers: Array.isArray(theme.headline_numbers) ? theme.headline_numbers.filter(known) : [],
  }));
}

/** The parts of an agent's answer after its overview: "trend", "momentum" and so on, in the order of the schema. */
export function sectionsOf(output: unknown): { name: string; content: string }[] {
  return Object.entries(isObject(output) ? output : {})
    .filter(([name, content]) => name !== "overview" && typeof content === "string")
    .map(([name, content]) => ({ name: name[0].toUpperCase() + name.slice(1), content: content as string }));
}

export type Signal = { area: string; direction: string; detail: string; isWeak: boolean };

// "They agree: positive (price trend, headline mood)" looks the same, but it is not an area.
const SIGNAL = /^(?!They )([^:]+): (positive|negative|mixed|neutral|not enough data) \((.*)\)(, weak evidence)?$/;

/** analysis/signals.py writes these lines: first one for each area, then how they compare. */
export function readComparison(lines: string[]): { signals: Signal[]; summary: string[] } {
  const signals: Signal[] = [];
  const summary: string[] = [];
  for (const line of lines) {
    const match = SIGNAL.exec(line);
    if (match) signals.push({ area: match[1], direction: match[2], detail: match[3], isWeak: match[4] !== undefined });
    else summary.push(line); // also a line that we do not know, so nothing is hidden
  }
  return { signals, summary };
}
