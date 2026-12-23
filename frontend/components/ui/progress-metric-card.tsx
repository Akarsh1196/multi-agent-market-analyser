"use client";

/*
 * One big figure with its change, a time range, and a small chart.
 *
 * Adapted from "Progress Metric Card" by @makviesainte: https://21st.dev/@makviesainte/components/progress-metric-card
 * From the original: the switch between line and bars, the change next to the range, the tint with its dots, and the row
 * with the extremes.
 * Changed: our own colours, a small SVG instead of the Recharts library, and it calculates nothing: all texts are props.
 */
import { ArrowDownRightIcon, ArrowUpRightIcon, ChartColumnIcon, ChartLineIcon, ChevronDownIcon, MinusIcon } from "lucide-react";
import { type PointerEvent, type ReactNode, useId, useState } from "react";
import { cn } from "@/lib/utils";

export type MetricPoint = { value: number; text: string; note: string };
export type MetricTrend = "up" | "down" | "flat";

const TRENDS = {
  up: { icon: ArrowUpRightIcon, className: "text-positive" },
  down: { icon: ArrowDownRightIcon, className: "text-negative" },
  flat: { icon: MinusIcon, className: "text-muted-foreground" },
};

type ProgressMetricCardProps = {
  title: string;
  value: string;
  unit?: string | null;
  note: string;
  change?: string;
  trend: MetricTrend;
  /** The names of the two charts. Without the second one there is no switch. */
  kinds: { line: string; bars?: string };
  isBars: boolean;
  onKindChange: (isBars: boolean) => void;
  ranges: { id: string; name: string }[];
  range: string;
  onRangeChange: (id: string) => void;
  points: MetricPoint[];
  footer: ReactNode;
  className?: string;
};

export function ProgressMetricCard(props: ProgressMetricCardProps) {
  const { title, value, unit, note, change, trend, kinds, isBars, onKindChange, ranges, range, onRangeChange, points, footer, className } = props;
  const id = useId();
  const { icon: Arrow, className: color } = TRENDS[trend];
  const choices = [
    { name: kinds.line, icon: ChartLineIcon, bars: false },
    ...(kinds.bars ? [{ name: kinds.bars, icon: ChartColumnIcon, bars: true }] : []),
  ];
  return (
    <section aria-labelledby={id} className={cn("glass-panel relative isolate flex min-h-66 flex-col overflow-hidden rounded-panel", className)}>
      <div aria-hidden="true" className={cn("absolute inset-y-0 right-0 -z-10 w-3/4 mask-[linear-gradient(to_left,black,transparent)]", color)}>
        <div className="size-full bg-current opacity-12" />
        <div className="absolute inset-0 bg-[radial-gradient(currentColor_1px,transparent_1px)] bg-size-[14px_14px] opacity-25" />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 px-4 pt-3.5 sm:px-5">
        <div className="flex items-center gap-2.5">
          <h2 id={id} className="font-semibold tracking-tight">
            {title}
          </h2>
          {choices.length > 1 && (
            <div role="group" aria-label="Chart" className="flex rounded-full border bg-(--inner) p-0.5">
              {choices.map(({ name, icon: Icon, bars }) => (
                <button
                  key={name}
                  type="button"
                  aria-label={name}
                  title={name}
                  aria-pressed={bars === isBars}
                  onClick={() => onKindChange(bars)}
                  className="grid h-7 w-9 cursor-pointer place-items-center rounded-full text-muted-foreground transition-colors hover:text-foreground aria-pressed:bg-foreground aria-pressed:text-background pointer-coarse:h-10 pointer-coarse:w-11"
                >
                  <Icon aria-hidden="true" className="size-4" />
                </button>
              ))}
            </div>
          )}
        </div>
        <div className="flex items-center gap-2">
          {change && (
            <span className={cn("inline-flex items-center gap-0.5 text-sm font-semibold", color)}>
              <Arrow aria-hidden="true" className="size-4" />
              {change}
            </span>
          )}
          <span className="relative">
            <select
              aria-label="Time range"
              value={range}
              onChange={(event) => onRangeChange(event.target.value)}
              className="h-8 cursor-pointer appearance-none rounded-full bg-transparent pr-6 pl-2 text-sm hover:bg-(--inner) pointer-coarse:h-11 [&>option]:bg-popover [&>option]:text-popover-foreground"
            >
              {ranges.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </select>
            <ChevronDownIcon aria-hidden="true" className="pointer-events-none absolute top-1/2 right-1.5 size-3.5 -translate-y-1/2 text-muted-foreground" />
          </span>
        </div>
      </div>

      <div className="px-4 pt-2 pb-3 sm:px-5">
        <p className="text-[clamp(2.25rem,1.6rem+1.9vw,3.25rem)] leading-none font-bold tracking-[-0.045em]">
          {value}
          {unit && <span className="ml-1.5 text-sm font-medium tracking-normal text-muted-foreground">{unit}</span>}
        </p>
        <p className="mt-1.5 text-xs text-muted-foreground">{note}</p>
      </div>
      <MiniChart key={String(isBars) + range} points={points} isBars={isBars} className={color} />

      <div className="flex flex-wrap justify-between gap-x-4 gap-y-1 border-t border-(--line) bg-(--inner) px-4 py-2.5 text-xs sm:px-5">{footer}</div>
    </section>
  );
}

/** Only a picture: the figures around it say the same in words, and the visitor can point at a day to read it. */
function MiniChart({ points, isBars, className }: { points: MetricPoint[]; isBars: boolean; className: string }) {
  const [pointed, setPointed] = useState<number | null>(null);
  const fade = useId();
  const values = points.map((point) => point.value);
  const high = Math.max(...values);
  const low = isBars ? 0 : Math.min(...values); // a bar must start at zero, a line does not have to
  const column = 100 / points.length;
  const x = (index: number) => (isBars ? (index + 0.5) * column : (100 * index) / Math.max(1, points.length - 1));
  const y = (value: number) => 96 - ((value - low) / (high - low || 1)) * 92;
  const line = points.map((point, index) => `${x(index).toFixed(2)} ${y(point.value).toFixed(2)}`).join("L");
  const bars = points.map((point, index) => `M${(x(index) - column * 0.36).toFixed(2)} 100V${(100 - (point.value / (high || 1)) * 96).toFixed(2)}h${(column * 0.72).toFixed(3)}V100Z`);
  const shown = pointed ?? points.length - 1;
  const top = isBars ? 100 - (points[shown].value / (high || 1)) * 96 : y(points[shown].value);

  function point(event: PointerEvent<HTMLDivElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const share = (event.clientX - box.left) / box.width;
    const index = isBars ? Math.floor(share * points.length) : Math.round(share * (points.length - 1));
    setPointed(Math.min(points.length - 1, Math.max(0, index)));
  }

  return (
    <div
      aria-hidden="true"
      onPointerMove={point}
      onPointerLeave={() => setPointed(null)}
      className={cn("relative mr-4 min-h-22 grow touch-pan-y sm:mr-5", isBars && "ml-4 sm:ml-5", className)}
    >
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" className={cn("absolute inset-0 size-full overflow-visible", isBars ? "origin-bottom animate-grow-up" : "animate-draw")}>
        {isBars ? (
          <>
            <path d={bars.join("")} className="fill-current opacity-45" />
            <path d={bars[shown]} className="fill-current" />
          </>
        ) : (
          <>
            <linearGradient id={fade} x1="0" y1="0" x2="0" y2="1">
              <stop stopColor="currentColor" stopOpacity="0.26" />
              <stop offset="1" stopColor="currentColor" stopOpacity="0" />
            </linearGradient>
            <path d={`M${line}V100H0Z`} fill={`url(#${fade})`} />
            <path d={`M${line}`} vectorEffect="non-scaling-stroke" className="fill-none stroke-current stroke-2 [stroke-linejoin:round]" />
          </>
        )}
      </svg>
      {!isBars && (
        <span
          style={{ left: `${x(shown)}%`, top: `${top}%` }}
          className="absolute size-3 -translate-1/2 rounded-full border-2 border-(--mark-ring) bg-current"
        />
      )}
      {pointed !== null && (
        <span
          style={{ left: `clamp(2.5rem, ${x(shown)}%, 100% - 3rem)`, top: `${top}%` }}
          className={cn(
            "absolute z-10 -translate-x-1/2 rounded-lg border bg-popover px-2.5 py-1.5 text-center text-xs whitespace-nowrap text-popover-foreground shadow-lg",
            top > 45 ? "-mt-3 -translate-y-full" : "mt-3",
          )}
        >
          <span className="block font-semibold">{points[shown].text}</span>
          <span className="text-muted-foreground">{points[shown].note}</span>
        </span>
      )}
    </div>
  );
}
