"use client";

import { useMemo, useState } from "react";
import { Problem } from "@/components/problem";
import { type MetricPoint, ProgressMetricCard } from "@/components/ui/progress-metric-card";
import type { Period, PriceHistory } from "@/lib/api";
import { asSentence, formatDay, formatNumber, formatShort } from "@/lib/format";
import { daysOf, findPeriod, nameOf } from "@/lib/prices";
import type { Received } from "@/lib/use-answer";
import { cn } from "@/lib/utils";

const idOf = (period: Period) => String(period.months);

type PriceCardProps = {
  received: Received<PriceHistory> | null;
  onRetry: () => void;
  months: number | null;
  onMonthsChange: (months: number | null) => void;
  className?: string;
};

/** The last price and its way there. All figures were calculated by Python. */
export function PriceCard({ received, onRetry, months, onMonthsChange, className }: PriceCardProps) {
  if (!received) {
    return (
      <div role="status" className={cn("glass-panel flex min-h-66 animate-pulse flex-col rounded-panel p-5", className)}>
        <span className="sr-only">Loading the prices</span>
        <div className="h-6 w-28 rounded-md bg-(--track)" />
        <div className="mt-5 h-11 w-44 rounded-md bg-(--track)" />
        <div className="mt-6 min-h-24 grow rounded-md bg-(--track)" />
      </div>
    );
  }
  const { answer } = received;
  if (!answer.ok) {
    return <Problem heading="h2" title="No prices" text={asSentence(answer.message)} onRetry={answer.status === 404 ? undefined : onRetry} className={className} />;
  }
  return <Prices prices={answer.data} months={months} onMonthsChange={onMonthsChange} className={className} />;
}

type PricesProps = Pick<PriceCardProps, "months" | "onMonthsChange" | "className"> & { prices: PriceHistory };

function Prices({ prices, months, onMonthsChange, className }: PricesProps) {
  const [isVolume, setIsVolume] = useState(false);
  const period = findPeriod(prices.periods, months);
  const last = prices.rows[prices.rows.length - 1];
  const points = useMemo<MetricPoint[]>(
    () =>
      daysOf(prices.rows, period).flatMap(({ date, close, volume }) => {
        if (!isVolume) return [{ value: close, text: formatNumber(close), note: formatDay(date) }];
        return volume === null ? [] : [{ value: volume, text: `${formatShort(volume)} shares`, note: formatDay(date) }];
      }),
    [prices, period, isVolume],
  );
  const signed = (value: number | null, unit = "") => formatNumber(value, { sign: true, unit });
  const percent = period.percent;
  const facts: [string, string][] = isVolume
    ? [["Average", formatShort(period.volume_average)], ["Highest", formatShort(period.volume_high)]]
    : [["Highest", formatNumber(period.high)], ["Lowest", formatNumber(period.low)], ["Average", formatNumber(period.average)]];

  return (
    <ProgressMetricCard
      className={className}
      title={isVolume ? "Volume" : "Price"}
      value={isVolume ? formatShort(last.volume) : formatNumber(last.close)}
      unit={isVolume ? "shares" : prices.currency}
      note={`${isVolume ? "Traded" : "Closing price"} on ${formatDay(last.date)}`}
      change={isVolume || percent === null ? undefined : signed(percent, "%")}
      trend={isVolume || !percent ? "flat" : percent > 0 ? "up" : "down"}
      kinds={{ line: "Price as a line", bars: last.volume === null ? undefined : "Volume as bars" }}
      isBars={isVolume}
      onKindChange={setIsVolume}
      ranges={prices.periods.map((item) => ({ id: idOf(item), name: nameOf(item).name }))}
      range={idOf(period)}
      onRangeChange={(id) => onMonthsChange(id === "null" ? null : Number(id))}
      points={points}
      footer={
        <>
          <p className="text-muted-foreground">
            {isVolume ? (
              "The last day may still be open."
            ) : (
              <>
                <span className="font-semibold text-foreground">{signed(prices.day_change)}</span> ({signed(prices.day_percent, "%")}) since the day before
              </>
            )}
          </p>
          <dl className="flex flex-wrap gap-x-3">
            {facts.map(([name, value]) => (
              <div key={name} className="flex gap-1">
                <dt className="text-muted-foreground">{name}</dt>
                <dd className="font-semibold">{value}</dd>
              </div>
            ))}
          </dl>
        </>
      }
    />
  );
}
