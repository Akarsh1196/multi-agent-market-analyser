"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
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

type ProblemProps = { ticker?: string; title: string; text: string; onRetry?: () => void };

function Problem({ ticker, title, text, onRetry }: ProblemProps) {
  return (
    <div role="alert" className="max-w-2xl rounded-lg border border-l-4 border-l-destructive bg-card p-5">
      {ticker && <p className="mb-1 font-mono">{ticker}</p>}
      <h1 className="text-xl font-semibold">{title}</h1>
      <p className="mt-1 text-muted-foreground">{text}</p>
      {onRetry && (
        <Button variant="outline" className="mt-4 h-11 px-4 text-base" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  );
}

/** ticker is null if the address does not hold a valid one. */
export function StockView({ ticker }: { ticker: string | null }) {
  const [attempt, setAttempt] = useState(0);
  if (!ticker) return <Problem title={HEADINGS[400]} text="Try something like TCS.NS or AAPL." />;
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
      <Problem
        ticker={ticker}
        title={HEADINGS[answer.status] ?? "Something went wrong"}
        text={asSentence(answer.message)}
        onRetry={WORTH_RETRYING.includes(answer.status) ? onRetry : undefined}
      />
    );
  }
  const stock = answer.data;
  return (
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
      <p className="mt-10 max-w-2xl rounded-lg border border-dashed border-input p-5">
        Planned: the live report of the six agents will appear here.
      </p>
    </div>
  );
}
