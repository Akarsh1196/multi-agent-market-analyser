"use client";

import type { IChartApi, ISeriesApi, MouseEventParams } from "lightweight-charts";
import { useEffect, useMemo, useRef, useState } from "react";
import { Problem } from "@/components/problem";
import { Panel } from "@/components/ui/glassy-dashboard";
import type { PriceHistory } from "@/lib/api";
import { asSentence, describeAge, formatDay, formatNumber } from "@/lib/format";
import { type DayValues, daysOf, findPeriod, joinDays, monthEnds, nameOf } from "@/lib/prices";
import type { Received } from "@/lib/use-answer";
import { cn } from "@/lib/utils";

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
      <Canvas days={visible} shown={shown} onPoint={setPointed} />
      <p className="mt-3 text-sm text-muted-foreground">
        Daily closing prices from {formatDay(period.first_date)} to {formatDay(last.date)}, corrected for splits and dividends. The last
        one can still change while the market is open. Source: {prices.source}, fetched{" "}
        <time dateTime={prices.fetched_at}>{describeAge(prices.fetched_at, receivedAt)}</time>.
      </p>
      <p className="mt-2 text-xs text-muted-foreground">
        Chart drawn with{" "}
        <a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer" className="underline underline-offset-2">
          TradingView Lightweight Charts™<span className="sr-only"> (opens in a new tab)</span>
        </a>
        , Copyright © 2025 TradingView, Inc.
      </p>
      <MonthTable days={days} />
    </Panel>
  );
}

/** Waits until the browser has painted. In a hidden tab it paints nothing, so there it does not wait. */
function afterPaint() {
  return new Promise<void>((resolve) => {
    if (document.hidden) resolve();
    else requestAnimationFrame(() => setTimeout(resolve));
  });
}

type CanvasProps = { days: DayValues[]; shown: DayValues; onPoint: (day: DayValues | null) => void };
type Drawing = { chart: IChartApi; lines: ISeriesApi<"Line">[] };

function Canvas({ days, shown, onPoint }: CanvasProps) {
  const box = useRef<HTMLDivElement>(null);
  const [drawing, setDrawing] = useState<Drawing | null>(null);
  // The chart on the page right now. When a visitor comes back, React still knows the removed one for a moment.
  const live = useRef<Drawing | null>(null);
  const [width, setWidth] = useState(0);
  const [isBroken, setIsBroken] = useState(false);

  useEffect(() => {
    const element = box.current!;
    let isGone = false;
    let chart: IChartApi | undefined;
    let themes: MutationObserver | undefined;

    // Loaded only here, so the other pages do not download the chart library. The text is painted first.
    afterPaint().then(() => import("lightweight-charts")).then(
      ({ createChart, LineSeries, TickMarkType }) => {
        if (isGone) return;
        const color = (name: string) => getComputedStyle(element).getPropertyValue(name).trim();
        const made = createChart(element, {
          autoSize: true,
          // The credit that the licence asks for is written under the chart.
          layout: { background: { color: "transparent" }, fontFamily: getComputedStyle(element).fontFamily, attributionLogo: false },
          localization: { priceFormatter: (price: number) => price.toLocaleString("en-US", { maximumFractionDigits: 2 }) },
          rightPriceScale: { borderVisible: false, entireTextOnly: true },
          timeScale: {
            borderVisible: false,
            // By itself it writes "2" for 2 June, if that is the first trading day it can label.
            tickMarkFormatter: (time: unknown, type: number) => {
              const [day, month, year] = formatDay(time).split(" ");
              return type === TickMarkType.Year ? year : type === TickMarkType.Month ? month : `${day} ${month}`;
            },
          },
          // The whole range is always visible, so moving the chart has no use and would only stop the page from scrolling.
          handleScroll: false,
          handleScale: false,
        });
        chart = made;
        const lines: ISeriesApi<"Line">[] = LINES.map(() =>
          made.addSeries(LineSeries, { lineWidth: 2, priceLineVisible: false, lastValueVisible: false }),
        );
        const paint = () => {
          const [text, grid] = [color("--chart-text"), color("--chart-grid")];
          const cross = { color: text, labelBackgroundColor: text };
          made.applyOptions({
            layout: { textColor: text },
            grid: { vertLines: { visible: false }, horzLines: { color: grid } },
            crosshair: { vertLine: cross, horzLine: { ...cross, visible: false, labelVisible: false } },
          });
          lines.forEach((line, index) => line.applyOptions({ color: color(LINES[index].color) }));
        };
        paint();
        themes = new MutationObserver(paint);
        themes.observe(document.documentElement, { attributeFilter: ["class"] });
        made.timeScale().subscribeSizeChange(setWidth);
        live.current = { chart: made, lines };
        setDrawing(live.current);
      },
      () => setIsBroken(true),
    );
    return () => {
      isGone = true;
      themes?.disconnect();
      live.current = null;
      chart?.remove();
      setDrawing(null);
    };
  }, []);

  useEffect(() => {
    if (!drawing || drawing !== live.current) return;
    const { chart, lines } = drawing;
    lines.forEach((line, index) => {
      const { key } = LINES[index];
      line.setData(days.flatMap((day) => (day[key] === null ? [] : [{ time: day.date, value: day[key] }])));
    });
    chart.timeScale().fitContent();
    chart.clearCrosshairPosition();
    const byDate = new Map(days.map((day) => [day.date, day]));
    const point = ({ time }: MouseEventParams) => onPoint(byDate.get(String(time)) ?? null);
    chart.subscribeCrosshairMove(point);
    return () => chart.unsubscribeCrosshairMove(point);
  }, [drawing, days, onPoint]);

  function choose(index: number) {
    const day = days[index];
    live.current?.chart.setCrosshairPosition(day.close, day.date, live.current.lines[0]);
    onPoint(day);
  }
  function leave() {
    live.current?.chart.clearCrosshairPosition();
    onPoint(null);
  }

  if (isBroken) return <p className="mt-4 h-64 text-muted-foreground sm:h-96">The chart could not be loaded. The table below has the prices.</p>;
  return (
    <div className="relative mt-4 h-64 rounded-md outline-offset-4 outline-ring has-focus-visible:outline-2 sm:h-96">
      <div ref={box} aria-hidden="true" className={cn("h-full", drawing && "animate-draw")} />
      {/* An invisible slider over the chart: arrow keys or a finger choose the day, and screen readers say its values. */}
      <input
        type="range"
        aria-label="Day on the price chart"
        aria-valuetext={[formatDay(shown.date), ...LINES.map((line) => `${line.name} ${formatNumber(shown[line.key])}`)].join(", ")}
        min={0}
        max={days.length - 1}
        value={days.indexOf(shown)}
        onChange={(event) => choose(event.target.valueAsNumber)}
        onBlur={leave}
        style={{ width }}
        className="pointer-events-none absolute top-0 left-0 h-full touch-pan-y opacity-0 pointer-coarse:pointer-events-auto"
      />
    </div>
  );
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
          <thead className="sticky top-0 bg-popover">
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
