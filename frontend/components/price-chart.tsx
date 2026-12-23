"use client";

import type { IChartApi, ISeriesApi } from "lightweight-charts";
import { useEffect, useRef, useState } from "react";
import { Problem } from "@/components/problem";
import { type Answer, getPrices, type PriceHistory } from "@/lib/api";
import { asSentence, describeAge, formatDay, formatNumber } from "@/lib/format";
import { type DayValues, firstIndex, joinDays, monthEnds, type Range, RANGES } from "@/lib/prices";
import { cn } from "@/lib/utils";

const LINES = [
  { key: "close", name: "Closing price", color: "--chart-price" },
  { key: "average50", name: "50-day average", color: "--chart-average-50" },
  { key: "average200", name: "200-day average", color: "--chart-average-200" },
] as const;
const FRAME = "min-h-124 rounded-lg border bg-card p-5 sm:min-h-128";

export function PriceChart({ ticker }: { ticker: string }) {
  const [attempt, setAttempt] = useState(0);
  return <LoadedPrices key={`${ticker} ${attempt}`} ticker={ticker} onRetry={() => setAttempt(attempt + 1)} />;
}

function LoadedPrices({ ticker, onRetry }: { ticker: string; onRetry: () => void }) {
  const [result, setResult] = useState<{ answer: Answer<PriceHistory>; receivedAt: number } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    getPrices(ticker, controller.signal).then(
      (answer) => setResult({ answer, receivedAt: Date.now() }),
      () => {}, // it only throws when we stopped it ourselves
    );
    return () => controller.abort();
  }, [ticker]);

  if (!result) {
    return (
      <div role="status" className={cn(FRAME, "animate-pulse")}>
        <span className="sr-only">Loading the prices</span>
        <div className="h-6 w-32 rounded-md bg-muted" />
        <div className="mt-5 h-80 rounded-md bg-muted" />
      </div>
    );
  }
  const { answer, receivedAt } = result;
  if (!answer.ok) {
    return <Problem heading="h2" title="No price chart" text={asSentence(answer.message)} onRetry={answer.status === 404 ? undefined : onRetry} />;
  }
  return <Prices prices={answer.data} receivedAt={receivedAt} />;
}

function Prices({ prices, receivedAt }: { prices: PriceHistory; receivedAt: number }) {
  const [days] = useState(() => joinDays(prices));
  const [range, setRange] = useState<Range>(RANGES[2]);
  const [pointed, setPointed] = useState<DayValues | null>(null);
  const last = days[days.length - 1];
  const shown = pointed ?? last;
  return (
    <section aria-labelledby="price" className={FRAME}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="price" className="text-xl font-semibold">
          Price{prices.currency && <span className="font-normal text-muted-foreground"> in {prices.currency}</span>}
        </h2>
        <div role="group" aria-label="Time range" className="flex gap-1">
          {RANGES.map((item) => (
            <button
              key={item.label}
              type="button"
              aria-label={item.name}
              aria-pressed={item === range}
              onClick={() => setRange(item)}
              className="h-11 min-w-11 cursor-pointer rounded-md px-3 text-sm font-medium transition-colors hover:bg-accent aria-pressed:bg-foreground aria-pressed:text-background"
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>
      <dl className="mt-3 grid grid-cols-1 gap-x-6 gap-y-1 text-sm sm:flex sm:flex-wrap">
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
      <Canvas days={days} range={range} onPoint={setPointed} />
      <p className="mt-3 text-sm text-muted-foreground">
        Daily prices up to {formatDay(last.date)}, corrected for splits and dividends. The price of today can still change while the
        market is open. Source: {prices.source}, fetched{" "}
        <time dateTime={prices.fetched_at}>{describeAge(prices.fetched_at, receivedAt)}</time>.
      </p>
      <MonthTable days={days} />
    </section>
  );
}

type CanvasProps = { days: DayValues[]; range: Range; onPoint: (day: DayValues | null) => void };

function Canvas({ days, range, onPoint }: CanvasProps) {
  const box = useRef<HTMLDivElement>(null);
  const [chart, setChart] = useState<IChartApi | null>(null);
  const [isBroken, setIsBroken] = useState(false);

  useEffect(() => {
    const element = box.current!;
    let isGone = false;
    let made: IChartApi | undefined;
    let themes: MutationObserver | undefined;

    // Loaded only here, so the other pages do not download the chart library.
    import("lightweight-charts").then(
      ({ createChart, LineSeries, TickMarkType }) => {
        if (isGone) return;
        const color = (name: string) => getComputedStyle(element).getPropertyValue(name).trim();
        made = createChart(element, {
          autoSize: true,
          layout: { background: { color: "transparent" }, fontFamily: getComputedStyle(element).fontFamily },
          localization: { priceFormatter: (price: number) => price.toLocaleString("en-US", { maximumFractionDigits: 2 }) },
          rightPriceScale: { borderVisible: false, entireTextOnly: true },
          timeScale: {
            borderVisible: false,
            fixLeftEdge: true,
            fixRightEdge: true,
            // By itself it writes "2" for 2 June, if that is the first trading day it can label.
            tickMarkFormatter: (time: unknown, type: number) => {
              const [day, month, year] = formatDay(time).split(" ");
              return type === TickMarkType.Year ? year : type === TickMarkType.Month ? month : `${day} ${month}`;
            },
          },
          // The mouse wheel and a vertical swipe must scroll the page, not the chart.
          handleScroll: { mouseWheel: false, vertTouchDrag: false },
          handleScale: { mouseWheel: false },
        });
        const drawn = made;
        const series: ISeriesApi<"Line">[] = LINES.map((line) => {
          const points = drawn.addSeries(LineSeries, { lineWidth: 2, priceLineVisible: false, lastValueVisible: false });
          points.setData(days.flatMap((day) => (day[line.key] === null ? [] : [{ time: day.date, value: day[line.key]! }])));
          return points;
        });
        const paint = () => {
          const [text, grid] = [color("--chart-text"), color("--chart-grid")];
          const cross = { color: text, labelBackgroundColor: text };
          drawn.applyOptions({
            layout: { textColor: text },
            grid: { vertLines: { visible: false }, horzLines: { color: grid } },
            crosshair: { vertLine: cross, horzLine: { ...cross, visible: false, labelVisible: false } },
          });
          series.forEach((points, index) => points.applyOptions({ color: color(LINES[index].color) }));
        };
        paint();
        themes = new MutationObserver(paint);
        themes.observe(document.documentElement, { attributeFilter: ["class"] });
        const byDate = new Map(days.map((day) => [day.date, day]));
        drawn.subscribeCrosshairMove(({ time }) => onPoint(byDate.get(String(time)) ?? null));
        setChart(drawn);
      },
      () => setIsBroken(true),
    );
    return () => {
      isGone = true;
      themes?.disconnect();
      made?.remove();
      setChart(null);
    };
  }, [days, onPoint]);

  useEffect(() => {
    chart?.timeScale().setVisibleLogicalRange({ from: firstIndex(days, range.months), to: days.length - 1 });
  }, [chart, days, range]);

  if (isBroken) return <p className="mt-4 h-64 text-muted-foreground sm:h-80">The chart could not be loaded. The table below has the prices.</p>;
  return <div ref={box} aria-hidden="true" className="mt-4 h-64 sm:h-80" />;
}

/** The same lines as numbers, for screen readers and for everybody who prefers a table. */
function MonthTable({ days }: { days: DayValues[] }) {
  return (
    <details className="mt-3">
      <summary className="flex min-h-11 w-fit cursor-pointer items-center text-sm font-medium underline underline-offset-4">
        Show month-end prices as a table
      </summary>
      <div className="max-h-96 overflow-auto" tabIndex={0} role="region" aria-label="Month-end prices">
        <table className="w-full text-right text-sm">
          <thead className="sticky top-0 bg-card">
            <tr>
              {["Date", ...LINES.map((line) => line.name)].map((name) => (
                <th key={name} scope="col" className="border-b py-2 pl-3 font-medium first:pl-0 first:text-left">
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {monthEnds(days).map((day) => (
              <tr key={day.date} className="border-b last:border-0">
                <th scope="row" className="py-2 text-left font-normal whitespace-nowrap">
                  {formatDay(day.date)}
                </th>
                {LINES.map((line) => (
                  <td key={line.key} className="py-2 pl-3 font-mono">
                    {formatNumber(day[line.key])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}
