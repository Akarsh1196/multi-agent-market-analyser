"use client";

/*
 * The parts of a glass dashboard: a window, a dock, panels, tiles and thin meters.
 *
 * Adapted from "Glassy Dashboard" by @automateflows: https://21st.dev/@automateflows/components/glassy-dashboard
 * From the original: the layout, the glass recipe (it is in app/globals.css) and the dock with its sliding marker.
 * Changed: our own colours, fonts and background, CSS instead of GSAP, and no sample data.
 */
import type { LucideIcon } from "lucide-react";
import { type ReactNode, useEffect, useId, useRef } from "react";
import { HashLink } from "@/components/hash-link";
import { cn } from "@/lib/utils";

type StageProps = {
  /** A new value means that something else is shown, so the window goes back to its top. */
  view?: string;
  dock?: ReactNode;
  children: ReactNode;
};

/** On a big screen the window scrolls by itself. On a small one it grows and the page scrolls. */
export function Stage({ view, dock, children }: StageProps) {
  const area = useRef<HTMLDivElement>(null);
  const shown = useRef(view);

  useEffect(() => {
    if (shown.current === view) return;
    shown.current = view;
    window.scrollTo({ top: 0, behavior: "instant" });
    area.current!.scrollTo({ top: 0, behavior: "instant" });
    area.current!.focus({ preventScroll: true });
  }, [view]);

  // These keys move the page, but on a big screen the page stands still and the window has to move.
  useEffect(() => {
    function press(event: KeyboardEvent) {
      const box = area.current!;
      const target = event.target as Node;
      if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return;
      if (box.contains(target) || box.scrollHeight <= box.clientHeight) return; // the browser does it by itself
      if (!target.contains(box) && !event.key.startsWith("Page")) return; // the arrow keys belong to a text box
      const page = box.clientHeight * 0.85;
      const steps: Record<string, number> = {
        ArrowDown: 48, ArrowUp: -48, PageDown: page, PageUp: -page, " ": event.shiftKey ? -page : page, Home: -box.scrollHeight, End: box.scrollHeight,
      };
      if (!steps[event.key]) return;
      event.preventDefault();
      box.scrollBy({ top: steps[event.key] });
    }
    document.addEventListener("keydown", press);
    return () => document.removeEventListener("keydown", press);
  }, []);

  return (
    // The dock stands before the text, so the Tab key reaches it first. It must stay outside of the glass: an element with
    // a blur would otherwise carry the dock along when a phone scrolls.
    <div className="relative">
      {dock}
      {/* Where the page scrolls, the text fades out behind the dock. */}
      {dock && <div aria-hidden="true" className="pointer-events-none fixed inset-x-0 bottom-0 z-10 h-32 bg-linear-to-t from-(--surface) from-35% to-transparent window:hidden" />}
      <div className="glass-stage overflow-clip rounded-stage">
        <div
          ref={area}
          tabIndex={-1}
          className={cn(
            "flex flex-col px-4 pt-6 outline-none *:shrink-0 sm:px-7 lg:px-10 lg:pt-8 motion-safe:scroll-smooth",
            "window:h-[min(56rem,100dvh-10.5rem)] window:overflow-y-auto window:overscroll-contain window:scrollbar-thin",
            dock ? "pb-6 window:pb-14" : "pb-6 lg:pb-9",
          )}
        >
          {children}
        </div>
      </div>
    </div>
  );
}

export type DockItem = { href: `#${string}`; label: string; icon: LucideIcon };
type DockProps = { label: string; items: DockItem[]; current: string };

/** Links with a marker that slides to the open one. All columns have the same width, so nothing has to be measured. */
export function Dock({ label, items, current }: DockProps) {
  const place = items.findIndex((item) => item.href === current);
  return (
    <nav
      aria-label={label}
      style={{ gridTemplateColumns: `repeat(${items.length}, minmax(0, 1fr))` }}
      className="glass-bar fixed inset-x-3 bottom-[calc(2.5rem+env(safe-area-inset-bottom))] z-30 mx-auto grid max-w-160 rounded-full p-1 window:absolute window:-bottom-6.5"
    >
      <span
        aria-hidden="true"
        style={{ width: `calc((100% - 0.5rem) / ${items.length})`, transform: `translateX(${place * 100}%)` }}
        className="absolute inset-y-1 left-1 rounded-full bg-(--raised) shadow-[0_2px_8px_color-mix(in_oklab,var(--shade)_18%,transparent)] transition-transform duration-360 ease-[cubic-bezier(0.24,0.89,0.26,1)]"
      />
      {items.map(({ href, label: name, icon: Icon }) => (
        <HashLink
          key={href}
          href={href}
          aria-current={href === current ? "page" : undefined}
          className="relative flex h-12 items-center justify-center gap-0.5 rounded-full text-xs font-medium text-muted-foreground transition-colors hover:text-foreground max-[23rem]:text-[0.6875rem] max-[23rem]:tracking-tight aria-[current]:text-foreground max-lg:flex-col lg:h-11 lg:gap-2 lg:text-sm lg:font-semibold forced-colors:aria-[current]:outline-2"
        >
          <Icon aria-hidden="true" className="size-4" />
          {name}
        </HashLink>
      ))}
    </nav>
  );
}

type PanelProps = { title: string; note?: ReactNode; aside?: ReactNode; className?: string; children: ReactNode };

export function Panel({ title, note, aside, className, children }: PanelProps) {
  const id = useId();
  return (
    <section aria-labelledby={id} className={cn("glass-panel flex min-w-0 flex-col rounded-panel p-4 sm:px-5", className)}>
      <div className="mb-3 flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div className="flex-[1_1_12rem]">
          <h2 id={id} className="font-semibold tracking-tight">
            {title}
          </h2>
          {note && <p className="mt-0.5 text-[0.8125rem] text-muted-foreground">{note}</p>}
        </div>
        {aside}
      </div>
      {children}
    </section>
  );
}

/** Holds the tiles. It is a list of terms and values, so a screen reader reads each name with its figure. */
export function TileGroup({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <dl className={cn("glass-panel grid grid-cols-2 gap-1.75 rounded-panel bg-none bg-(--inner) p-1.5", className)}>{children}</dl>
  );
}

type TileProps = { label: string; aside?: ReactNode; value: ReactNode; note?: ReactNode; meter?: ReactNode };

export function Tile({ label, aside, value, note, meter }: TileProps) {
  return (
    <div className="glass-panel flex min-h-28 min-w-0 flex-col rounded-tile px-3 py-3">
      <dt className="flex items-start justify-between gap-2 text-[0.8125rem] leading-snug font-medium">
        {label}
        {aside}
      </dt>
      <dd className="mt-auto pt-2 text-[clamp(1.375rem,1rem+1.1vw,1.875rem)] leading-tight font-bold tracking-tight">{value}</dd>
      {meter && <dd className="mt-1.5">{meter}</dd>}
      <dd className="mt-1.5 min-h-4 text-xs text-muted-foreground">{note}</dd>
    </div>
  );
}

export type MeterProps = { value: number; min: number; max: number; ticks?: number[]; isBar?: boolean };

/** A thin line with a dot, or with a bar from its start. The figure is always written next to it, so this is only a picture. */
export function Meter({ value, min, max, ticks = [], isBar = false }: MeterProps) {
  const place = (number: number) => Math.min(100, Math.max(0, ((number - min) / (max - min)) * 100));
  return (
    <div aria-hidden="true" className="relative h-1.5 rounded-full bg-(--track)">
      {isBar && <div className="h-full origin-left animate-grow rounded-full bg-(--mark)" style={{ width: `${place(value)}%` }} />}
      {ticks.map((tick) => (
        <span key={tick} className="absolute -inset-y-0.75 w-0.5 -translate-x-1/2 rounded-full bg-muted-foreground" style={{ left: `${place(tick)}%` }} />
      ))}
      {!isBar && (
        <span
          className="absolute top-1/2 size-3.5 -translate-1/2 rounded-full border-2 border-(--mark-ring) bg-(--mark)"
          style={{ left: `${place(value)}%` }}
        />
      )}
    </div>
  );
}
