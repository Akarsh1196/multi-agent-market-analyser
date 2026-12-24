"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Direction } from "@/components/direction";
import { ChartCredit, LineChart, MonthTable } from "@/components/line-chart";
import { Problem } from "@/components/problem";
import { SearchBox } from "@/components/search-box";
import { StockSkeleton } from "@/components/stock-view";
import { Tags } from "@/components/tags";
import { Panel, Stage } from "@/components/ui/glassy-dashboard";
import { type ComparedStock, type ComparedStocks, getComparison } from "@/lib/api";
import { companyRows, priceRows, type Row } from "@/lib/compare";
import { asSentence, describeAge, exchangeName, formatDay, formatNumber } from "@/lib/format";
import { comparePath, stockPath } from "@/lib/ticker";
import { useAnswer } from "@/lib/use-answer";

const KEYS = ["first", "second"] as const;
const COLORS = ["--chart-price", "--chart-average-50"];
const WORTH_RETRYING = [0, 429, 500, 503];

/** tickers has none, one or two stocks. It is null if the address does not hold valid ones. */
export function CompareView({ tickers }: { tickers: string[] | null }) {
  if (tickers?.length === 2) {
    const pair = tickers.map(encodeURIComponent).join("/");
    return <Loaded key={pair} pair={pair} />; // a new key starts again from the loading state
  }
  return (
    <Stage>
      {tickers ? <Chooser chosen={tickers[0]} /> : <Problem title="That is not a pair of tickers" text="Choose the two stocks again." className="mb-6 max-w-2xl" />}
      {!tickers && <Chooser isBelow />}
    </Stage>
  );
}

function Chooser({ chosen, isBelow = false }: { chosen?: string; isBelow?: boolean }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const Heading = isBelow ? "h2" : "h1";

  function choose(ticker: string) {
    if (ticker === chosen) return setError(`${ticker} is already chosen. Look for another stock.`);
    setError(null);
    router.push(chosen ? comparePath(chosen, ticker) : comparePath(ticker));
    document.getElementById("content")?.focus({ preventScroll: true });
  }
  return (
    <section className="max-w-2xl animate-rise">
      <Heading className="text-title font-bold">{chosen ? `Compare ${chosen} with another stock` : "Compare two stocks"}</Heading>
      <p className="mt-3 mb-7 text-muted-foreground">You see both price lines and the company figures side by side. There is no winner, and no AI is used.</p>
      <SearchBox key={chosen} label={chosen ? "The second stock" : "The first stock"} onChoose={choose} />
      <p role="status" className="mt-3 text-sm text-destructive">
        {error}
      </p>
    </section>
  );
}

function Loaded({ pair }: { pair: string }) {
  const { received, retry } = useAnswer(getComparison, pair);
  if (!received) return <StockSkeleton />;
  const { answer, receivedAt } = received;
  if (!answer.ok) {
    return (
      <Stage>
        <Problem title="These stocks can't be compared" text={asSentence(answer.message)} onRetry={WORTH_RETRYING.includes(answer.status) ? retry : undefined} className="max-w-2xl" />
        <Link href="/compare" className="mt-5 w-fit underline underline-offset-4">
          Choose other stocks
        </Link>
      </Stage>
    );
  }
  return <Comparison data={answer.data} receivedAt={receivedAt} />;
}

function Comparison({ data, receivedAt }: { data: ComparedStocks; receivedAt: number }) {
  const { stocks, rows, correlation, notes } = data;
  const [pointed, setPointed] = useState<ComparedStocks["rows"][number] | null>(null);
  const shown = pointed ?? rows[rows.length - 1];
  const lines = stocks.map((stock, index) => ({ key: KEYS[index], name: stock.ticker, color: COLORS[index] }));
  const [start, end] = [rows[0], rows[rows.length - 1]].map((row) => formatDay(row.date));
  return (
    <Stage>
      <header className="mb-5 flex animate-rise flex-wrap items-end justify-between gap-x-10 gap-y-3">
        <div>
          <h1 className="text-title font-bold wrap-anywhere">
            {stocks[0].ticker} and {stocks[1].ticker}
          </h1>
          <p className="mt-2 text-sm text-muted-foreground">Side by side, without a winner. A look back, not a forecast.</p>
        </div>
        <Link href="/compare" className="inline-flex min-h-6 items-center text-sm font-medium underline underline-offset-4">
          Compare other stocks
        </Link>
      </header>
      <div className="grid gap-3">
        <Panel title="Both prices, starting at 100" note="110 means 10% more than on the first day." aside={<Tags names={["Maths"]} />} className="animate-rise">
          <dl className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
            <div className="sm:w-28">
              <dt className="sr-only">Date</dt>
              <dd>{formatDay(shown.date)}</dd>
            </div>
            {lines.map((line) => (
              <div key={line.key} className="flex items-center gap-2">
                <span aria-hidden="true" className="h-0.5 w-4 rounded-full" style={{ background: `var(${line.color})` }} />
                <dt className="text-muted-foreground">{line.name}</dt>
                <dd className="font-mono">{formatNumber(shown[line.key])}</dd>
              </div>
            ))}
          </dl>
          <LineChart label="Day on the chart of both prices" lines={lines} days={rows} shown={shown} onPoint={setPointed} />
          <p className="mt-3 text-sm text-muted-foreground">
            {rows.length} days from {start} to {end}, on which both stocks have a price. Corrected for splits and dividends. The last price can still change while a market is open.
          </p>
          <ChartCredit />
          <MonthTable title="month-end values" lines={lines} days={rows} />
        </Panel>
        {notes.length > 0 && (
          <Panel title="Keep in mind" aside={<Tags names={["Rules"]} />} className="animate-rise">
            <ul className="list-disc space-y-1.5 pl-4 text-sm text-muted-foreground">
              {notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
            </ul>
          </Panel>
        )}
        <div className="grid items-start gap-3 lg:grid-cols-2">
          <Figures title="Price" note={`Both on the same days, ${start} to ${end}. Only the trend uses all prices.`} stocks={stocks} rows={priceRows(stocks)}>
            {correlation !== null && (
              <p className="mt-3 text-sm text-muted-foreground">
                Correlation of their daily changes: <span className="font-semibold text-foreground">{formatNumber(correlation)}</span>. 1 means that they always move together, 0 that their moves have no link.
              </p>
            )}
          </Figures>
          <Figures title="Company" note="Only ratios and percentages, so the currency does not matter." stocks={stocks} rows={companyRows(stocks)} />
        </div>
        <ul className="space-y-1 text-xs text-muted-foreground">
          {stocks.map((stock) => (
            <li key={stock.ticker}>
              {stock.ticker}: {stock.source}, prices fetched <time dateTime={stock.prices_fetched_at}>{describeAge(stock.prices_fetched_at, receivedAt)}</time>
              {stock.company && (
                <>
                  , company figures <time dateTime={stock.company_fetched_at}>{describeAge(stock.company_fetched_at, receivedAt)}</time>
                </>
              )}
            </li>
          ))}
        </ul>
      </div>
    </Stage>
  );
}

type FiguresProps = { title: string; note: string; stocks: ComparedStock[]; rows: Row[]; children?: React.ReactNode };

function Figures({ title, note, stocks, rows, children }: FiguresProps) {
  return (
    <Panel title={title} note={note} aside={<Tags names={["Maths"]} />} className="animate-rise">
      <table className="w-full table-fixed text-sm">
        <thead>
          <tr className="border-b border-(--line) text-left align-top">
            <th scope="col" className="w-[30%] pb-2">
              <span className="sr-only">Figure</span>
            </th>
            {stocks.map((stock, index) => (
              <th key={stock.ticker} scope="col" className="pb-2 pl-3 font-medium wrap-anywhere">
                <span aria-hidden="true" className="mb-1.5 block h-0.5 w-4 rounded-full" style={{ background: `var(${COLORS[index]})` }} />
                <Link href={stockPath(stock.ticker)} className="font-mono font-semibold underline underline-offset-4">
                  {stock.ticker}
                </Link>
                <span className="mt-0.5 block text-xs font-normal text-muted-foreground">
                  {stock.name}
                  {stock.exchange && `, ${exchangeName(stock.exchange)}`}
                </span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-(--line)">
          {rows.map((row) => (
            <tr key={row.label} className="align-top">
              <th scope="row" className="py-2 text-left font-normal text-muted-foreground">
                {row.label}
              </th>
              {row.cells.map((cell, index) => (
                <td key={stocks[index].ticker} className="py-2 pl-3">
                  {cell.direction ? <Direction name={cell.direction} /> : <span className="font-semibold">{cell.value}</span>}
                  {cell.note && <span className="block text-xs text-muted-foreground">{cell.note}</span>}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {children}
    </Panel>
  );
}
