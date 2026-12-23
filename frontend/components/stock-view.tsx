"use client";

import { useEffect, useState } from "react";
import { LiveReport } from "@/components/live-report";
import { PriceChart } from "@/components/price-chart";
import { Problem } from "@/components/problem";
import { SearchBox } from "@/components/search-box";
import { type Answer, getStock, type Stock } from "@/lib/api";
import { asSentence, describeAge, exchangeName } from "@/lib/format";

const HEADINGS: Record<number, string> = {
  0: "The analysis server can't be reached",
  400: "That is not a ticker",
  404: "No report for this stock",
  429: "Too many requests",
  503: "Yahoo Finance can't be reached",
};
const WORTH_RETRYING = [0, 429, 500, 503];

export function StockSkeleton() {
  return (
    <div role="status" className="animate-pulse">
      <span className="sr-only">Loading the company</span>
      <div className="h-6 w-28 rounded-md bg-muted" />
      <div className="mt-3 h-10 w-full max-w-md rounded-md bg-muted" />
      <div className="mt-4 h-5 w-full max-w-xs rounded-md bg-muted" />
    </div>
  );
}

/** The search box comes with the answer and not before it, so that a report never pushes it down. */
function WithSearch({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-12">
      {children}
      <div className="max-w-2xl">
        <SearchBox label="Look up another stock" />
      </div>
    </div>
  );
}

/** ticker is null if the address does not hold a valid one. */
export function StockView({ ticker }: { ticker: string | null }) {
  const [attempt, setAttempt] = useState(0);
  if (!ticker) {
    return (
      <WithSearch>
        <Problem title={HEADINGS[400]} text="Try something like TCS.NS or AAPL." />
      </WithSearch>
    );
  }
  // A new key starts again from the loading state, for a new stock and for a new attempt.
  return <LoadedStock key={`${ticker} ${attempt}`} ticker={ticker} onRetry={() => setAttempt(attempt + 1)} />;
}

function LoadedStock({ ticker, onRetry }: { ticker: string; onRetry: () => void }) {
  const [result, setResult] = useState<{ answer: Answer<Stock>; receivedAt: number } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    getStock(ticker, controller.signal).then(
      (answer) => setResult({ answer, receivedAt: Date.now() }),
      () => {}, // it only throws when we stopped it ourselves
    );
    return () => controller.abort();
  }, [ticker]);

  if (!result) return <StockSkeleton />;
  const { answer, receivedAt } = result;
  if (!answer.ok) {
    return (
      <WithSearch>
        <Problem
          ticker={ticker}
          title={HEADINGS[answer.status] ?? "Something went wrong"}
          text={asSentence(answer.message)}
          onRetry={WORTH_RETRYING.includes(answer.status) ? onRetry : undefined}
        />
      </WithSearch>
    );
  }
  const stock = answer.data;
  return (
    <WithSearch>
      <div className="animate-rise">
        <p className="font-mono text-lg">{stock.ticker}</p>
        <h1 className="mt-1 text-title font-semibold">{stock.name}</h1>
        <p className="mt-3 text-muted-foreground">
          {[stock.exchange && exchangeName(stock.exchange), stock.currency].filter(Boolean).join(", ")}
        </p>
        <p className="mt-1 text-sm text-muted-foreground">
          Source: {stock.source}, fetched{" "}
          <time dateTime={stock.fetched_at}>{describeAge(stock.fetched_at, receivedAt)}</time>
        </p>
        <div className="mt-8 flex flex-col gap-10">
          <PriceChart ticker={stock.ticker} />
          <LiveReport ticker={stock.ticker} />
        </div>
      </div>
    </WithSearch>
  );
}
