"use client";

import type { IChartApi, ISeriesApi, MouseEventParams } from "lightweight-charts";
import { useEffect, useRef, useState } from "react";
import { formatDay, formatNumber } from "@/lib/format";
import { monthEnds } from "@/lib/prices";
import { cn } from "@/lib/utils";

/** Waits until the browser has painted. In a hidden tab it paints nothing, so there it does not wait. */
function afterPaint() {
  return new Promise<void>((resolve) => {
    if (document.hidden) resolve();
    else requestAnimationFrame(() => setTimeout(resolve));
  });
}

/** key is the field of a day that this line shows, color the name of a CSS variable. */
export type Line<Key extends string> = { key: Key; name: string; color: string };
type Day<Key extends string> = { date: string } & Record<Key, number | null>;

type LineChartProps<Key extends string, D extends Day<Key>> = {
  label: string;
  /** Their number and colours must stay the same as long as the chart is shown. The first one has a value on every day. */
  lines: readonly Line<Key>[];
  days: D[];
  shown: D;
  onPoint: (day: D | null) => void;
};
type Drawing = { chart: IChartApi; lines: ISeriesApi<"Line">[] };

/** A chart that a mouse, a finger, the arrow keys and a screen reader can use. */
export function LineChart<Key extends string, D extends Day<Key>>({ label, lines: names, days, shown, onPoint }: LineChartProps<Key, D>) {
  const [first] = useState(names); // the chart is made only once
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
        const lines: ISeriesApi<"Line">[] = first.map(() =>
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
          lines.forEach((line, index) => line.applyOptions({ color: color(first[index].color) }));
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
  }, [first]);

  useEffect(() => {
    if (!drawing || drawing !== live.current) return;
    const { chart, lines } = drawing;
    lines.forEach((line, index) => {
      const { key } = first[index];
      line.setData(
        days.flatMap((day) => {
          const value: number | null = day[key];
          return value === null ? [] : [{ time: day.date, value }];
        }),
      );
    });
    chart.timeScale().fitContent();
    chart.clearCrosshairPosition();
    const byDate = new Map(days.map((day) => [day.date, day]));
    const point = ({ time }: MouseEventParams) => onPoint(byDate.get(String(time)) ?? null);
    chart.subscribeCrosshairMove(point);
    return () => chart.unsubscribeCrosshairMove(point);
  }, [drawing, days, onPoint, first]);

  function choose(index: number) {
    const day = days[index];
    live.current?.chart.setCrosshairPosition(day[first[0].key] ?? 0, day.date, live.current.lines[0]);
    onPoint(day);
  }
  function leave() {
    live.current?.chart.clearCrosshairPosition();
    onPoint(null);
  }

  if (isBroken) return <p className="mt-4 h-64 text-muted-foreground sm:h-96">The chart could not be loaded. The table below has the numbers.</p>;
  return (
    <div className="relative mt-4 h-64 rounded-md outline-offset-4 outline-ring has-focus-visible:outline-2 sm:h-96">
      <div ref={box} aria-hidden="true" className={cn("h-full", drawing && "animate-draw")} />
      {/* An invisible slider over the chart: arrow keys or a finger choose the day, and screen readers say its values. */}
      <input
        type="range"
        aria-label={label}
        aria-valuetext={[formatDay(shown.date), ...names.map((line) => `${line.name} ${formatNumber(shown[line.key])}`)].join(", ")}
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
export function MonthTable<Key extends string, D extends Day<Key>>({ title, lines, days }: { title: string; lines: readonly Line<Key>[]; days: D[] }) {
  return (
    <details className="mt-3">
      <summary className="flex min-h-11 w-fit cursor-pointer items-center text-sm font-medium underline underline-offset-4">
        Show {title} as a table
      </summary>
      <div className="max-h-96 overflow-auto" tabIndex={0} role="region" aria-label={title[0].toUpperCase() + title.slice(1)}>
        <table className="w-full text-right text-sm">
          <thead className="sticky top-0 bg-popover">
            <tr>
              {["Date", ...lines.map((line) => line.name)].map((name) => (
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
                {lines.map((line) => (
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

/** The licence of the chart library asks for this. */
export function ChartCredit() {
  return (
    <p className="mt-2 text-xs text-muted-foreground">
      Chart drawn with{" "}
      <a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer" className="underline underline-offset-2">
        TradingView Lightweight Charts™<span className="sr-only"> (opens in a new tab)</span>
      </a>
      , Copyright © 2025 TradingView, Inc.
    </p>
  );
}
