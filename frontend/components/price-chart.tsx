"use client";

import { useMemo, useState } from "react";
import { ChartCredit, LineChart, MonthTable } from "@/components/line-chart";
import { Problem } from "@/components/problem";
import { Panel } from "@/components/ui/glassy-dashboard";
import type { PriceHistory } from "@/lib/api";
import { asSentence, describeAge, formatDay, formatNumber } from "@/lib/format";
import { type DayValues, daysOf, findPeriod, joinDays, nameOf } from "@/lib/prices";
import type { Received } from "@/lib/use-answer";

const LINES = [
  { key: "close", name: "Closing price", color: "--chart-price" },
  { key: "average50", name: "50-day average", color: "--chart-average-50" },
  { key: "average200", name: "200-day average", color: "--chart-average-200" },
] as const;

type Months = { months: number | null; onMonthsChange: (months: number | null) => void };
type PriceChartProps = Months & { received: Received<PriceHistory> | null; onRetry: () => void };

/** The big chart with its averages. The time range is the same as on the overview. */
export function PriceChart({ received, onRetry, ...range }: PriceChartProps) {
  if (!received) {
    return (
      <div role="status" className="glass-panel min-h-128 animate-pulse rounded-panel p-5">
        <span className="sr-only">Loading the prices</span>
        <div className="h-6 w-32 rounded-md bg-(--track)" />
        <div className="mt-5 h-80 rounded-md bg-(--track)" />
      </div>
    );
  }
  const { answer, receivedAt } = received;
  if (!answer.ok) {
    return <Problem heading="h2" title="No price chart" text={asSentence(answer.message)} onRetry={answer.status === 404 ? undefined : onRetry} />;
  }
  return <Prices prices={answer.data} receivedAt={receivedAt} {...range} />;
}

function Prices({ prices, receivedAt, months, onMonthsChange }: Months & { prices: PriceHistory; receivedAt: number }) {
  const [days] = useState(() => joinDays(prices));
  const [pointed, setPointed] = useState<DayValues | null>(null);
  const last = days[days.length - 1];
  const period = findPeriod(prices.periods, months);
  // The chart gets only the days of the range: then it knows its edges and does not cut off the first label.
  const visible = useMemo(() => daysOf(days, period), [days, period]);
  const shown = pointed ?? last;
  const facts = [
    ["Change", `${formatNumber(period.change, { sign: true })} (${formatNumber(period.percent, { sign: true, unit: "%" })})`],
    ["Highest", formatNumber(period.high)],
    ["Lowest", formatNumber(period.low)],
    ["Average", formatNumber(period.average)],
  ];
  return (
    <Panel
      title={prices.currency ? `Price in ${prices.currency}` : "Price"}
      className="animate-rise"
      aside={
        <div role="group" aria-label="Time range" className="flex rounded-full border bg-(--inner) p-0.5">
          {prices.periods.map((item) => {
            const { label, name } = nameOf(item);
            return (
              <button
                key={label}
                type="button"
                aria-label={`${label}: ${name}`}
                aria-pressed={item === period}
                onClick={() => {
                  onMonthsChange(item.months);
                  setPointed(null); // the chosen day may not be part of the new range
                }}
                className="h-9 min-w-11 cursor-pointer rounded-full px-3 text-sm font-medium transition-colors hover:bg-(--inner) aria-pressed:bg-foreground aria-pressed:text-background pointer-coarse:h-11"
              >
                {label}
              </button>
            );
          })}
        </div>
      }
    >
      <dl className="grid grid-cols-2 gap-3 rounded-tile bg-(--inner) px-4 py-3 sm:grid-cols-4">
        {facts.map(([name, value]) => (
          <div key={name}>
            <dt className="text-xs text-muted-foreground">{name}</dt>
            <dd className="mt-0.5 font-semibold">{value}</dd>
          </div>
        ))}
      </dl>
      <dl className="mt-4 grid grid-cols-1 gap-x-6 gap-y-1 text-sm sm:flex sm:flex-wrap">
        <div className="flex gap-2 sm:w-28">
          <dt className="sr-only">Date</dt>
          <dd>{formatDay(shown.date)}</dd>
        </div>
        {LINES.map((line) => (
          <div key={line.key} className="flex items-center gap-2">
            <span aria-hidden="true" className="h-0.5 w-4 rounded-full" style={{ background: `var(${line.color})` }} />
            <dt className="text-muted-foreground">{line.name}</dt>
            <dd className="font-mono">{formatNumber(shown[line.key])}</dd>
          </div>
        ))}
      </dl>
      <LineChart label="Day on the price chart" lines={LINES} days={visible} shown={shown} onPoint={setPointed} />
      <p className="mt-3 text-sm text-muted-foreground">
        Daily closing prices from {formatDay(period.first_date)} to {formatDay(last.date)}, corrected for splits and dividends. The last
        one can still change while the market is open. Source: {prices.source}, fetched{" "}
        <time dateTime={prices.fetched_at}>{describeAge(prices.fetched_at, receivedAt)}</time>.
      </p>
      <ChartCredit />
      <MonthTable title="month-end prices" lines={LINES} days={days} />
    </Panel>
  );
}
