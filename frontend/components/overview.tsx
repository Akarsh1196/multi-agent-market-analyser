"use client";

import { ArrowRightIcon } from "lucide-react";
import { useState } from "react";
import { AgentIcon } from "@/components/agent-icon";
import { Direction } from "@/components/direction";
import { HashLink } from "@/components/hash-link";
import { DataAge, Lines, ShortAnswer, Status } from "@/components/status";
import { Tags } from "@/components/tags";
import { Team } from "@/components/team";
import { Button } from "@/components/ui/button";
import { Meter, Panel, Tile, TileGroup } from "@/components/ui/glassy-dashboard";
import { ANALYSTS, MANAGER } from "@/lib/agents";
import { readComparison, tilesOf } from "@/lib/details";
import { asSentence, NO_DATA } from "@/lib/format";
import { describeWarning, type LiveReport, statusOf } from "@/lib/report";
import { cn } from "@/lib/utils";

type Part = { report: LiveReport; className?: string };

/** Everything at a glance. The other parts of the page have the details. */
export function Overview({ report, price }: { report: LiveReport; price: React.ReactNode }) {
  return (
    <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-[1.05fr_1fr_1.05fr]">
      {price}
      <Tiles report={report} className="animate-rise [animation-delay:60ms]" />
      <Signals report={report} className="animate-rise [animation-delay:120ms]" />
      <Summary report={report} className="animate-rise [animation-delay:160ms]" />
      <Results report={report} className="animate-rise [animation-delay:200ms] md:col-span-2" />
      <Warnings warnings={report.warnings} className="animate-rise md:col-span-2 xl:col-span-3" />
    </div>
  );
}

function Tiles({ report, className }: Part) {
  return (
    <TileGroup className={className}>
      {tilesOf(report.data).map((tile) => {
        if (!report.sources) return <Tile key={tile.label} label={tile.label} aside={<Tags names={[tile.by]} />} value={<Lines isActive count={1} />} />;
        const isMissing = tile.value === NO_DATA;
        return (
          <Tile
            key={tile.label}
            label={tile.label}
            aside={<Tags names={[tile.by]} />}
            value={isMissing ? <span className="text-sm font-medium tracking-normal text-muted-foreground">{NO_DATA}</span> : tile.value}
            meter={tile.meter && <Meter {...tile.meter} />}
            note={
              <span className="flex flex-wrap items-center gap-x-1.5">
                {tile.direction && <Direction name={tile.direction} className="gap-1 [&_svg]:size-3.5" />}
                <span className="first-letter:uppercase">{tile.note}</span>
              </span>
            }
          />
        );
      })}
    </TileGroup>
  );
}

function Signals({ report, className }: Part) {
  const { signals } = readComparison(report.comparison);
  return (
    <Panel title="Where each area points" note="A look back. Not a rating and not a forecast." aside={<Tags names={["Rules"]} />} className={className}>
      {signals.length === 0 && (report.sources ? <p className="text-sm text-muted-foreground">{NO_DATA}</p> : <Lines isActive count={6} />)}
      <dl className="divide-y divide-(--line)">
        {signals.map((signal) => (
          <div key={signal.area} className="grid animate-rise grid-cols-[1fr_auto] gap-x-3 gap-y-0.5 py-2 first:pt-0">
            <dt className="text-sm font-medium">{signal.area}</dt>
            <dd className="text-sm">
              <Direction name={signal.direction} />
            </dd>
            <dd className="col-span-2 line-clamp-2 text-xs text-muted-foreground">
              {asSentence(signal.detail)}
              {signal.isWeak && " Weak evidence."}
            </dd>
          </div>
        ))}
      </dl>
    </Panel>
  );
}

/** Lights up once when an answer arrives, but not again when the visitor comes back to it. */
function useGlow(isDone: boolean) {
  const [hasGlowed, setHasGlowed] = useState(isDone);
  return {
    className: isDone && !hasGlowed ? "animate-finish" : "",
    onAnimationEnd: (event: React.AnimationEvent) => event.animationName === "finish" && setHasGlowed(true),
  };
}

function Summary({ report, className }: Part) {
  const status = statusOf("manager", report);
  const glow = useGlow(status === "done");
  return (
    // "dark" gives everything inside the light text colours, because this card is always dark.
    <section aria-labelledby="summary" aria-busy={status === "working"} className={cn("dark glass-panel glass-feature rounded-panel text-foreground", className)}>
      <div onAnimationEnd={glow.onAnimationEnd} className={cn("flex h-full min-h-72 flex-col rounded-panel p-4 sm:p-5", glow.className)}>
        <div className="mb-3 flex items-center justify-between gap-3">
          <h2 id="summary" className="font-semibold tracking-tight">
            The {MANAGER.name}&apos;s summary
          </h2>
          <Status id="manager" report={report} />
        </div>
        {status === "waiting" && <p className="mb-4 text-sm text-muted-foreground">Starts when all five agents are finished.</p>}
        {status === "waiting" || status === "working" ? (
          <Lines isActive={status === "working"} count={6} />
        ) : (
          <ShortAnswer id="manager" report={report} className="leading-relaxed" />
        )}
        <div className="mt-auto flex flex-wrap items-center justify-between gap-3 pt-4">
          <Tags names={["LLM"]} />
          <HashLink href="#agreement" className="group inline-flex min-h-6 items-center gap-1.5 rounded-md text-sm font-medium underline-offset-4 hover:underline">
            Where the agents agree
            <ArrowRightIcon aria-hidden="true" className="size-4 transition-transform group-hover:translate-x-0.5" />
          </HashLink>
          {status === "done" && (
            <HashLink href="#debate" className="group inline-flex min-h-6 items-center gap-1.5 rounded-md text-sm font-medium underline-offset-4 hover:underline">
              Bull vs Bear
              <ArrowRightIcon aria-hidden="true" className="size-4 transition-transform group-hover:translate-x-0.5" />
            </HashLink>
          )}
        </div>
      </div>
    </section>
  );
}

function Results({ report, className }: Part) {
  return (
    <Panel title="The five agents" note="Open one to see its figures, its full answer and its headlines." className={className}>
      <ul className="-mx-2 flex grow flex-col justify-between divide-y divide-(--line)">
        {ANALYSTS.map((agent) => (
          <Row key={agent.id} agent={agent} report={report} />
        ))}
      </ul>
    </Panel>
  );
}

function Row({ agent, report }: { agent: (typeof ANALYSTS)[number]; report: LiveReport }) {
  const status = statusOf(agent.id, report);
  const glow = useGlow(status === "done");
  return (
    <li
      aria-busy={status === "working"}
      onAnimationEnd={glow.onAnimationEnd}
      className={cn("relative grid grid-cols-[1fr_auto] items-center gap-x-5 gap-y-1.5 rounded-md px-2 py-2.5 transition-colors hover:bg-(--inner) lg:grid-cols-[11.5rem_1fr_7.5rem]", glow.className)}
    >
      <div className="flex items-center gap-3">
        <AgentIcon id={agent.id} />
        <div>
          <h3 className="text-sm font-semibold">
            <HashLink href={`#${agent.id}`} className="after:absolute after:inset-0 after:rounded-md">
              {agent.name}
            </HashLink>
          </h3>
          <Tags names={agent.by} className="mt-1" />
        </div>
      </div>
      <div className="max-lg:order-last max-lg:col-span-2">
        <ShortAnswer id={agent.id} report={report} className="line-clamp-2 text-[0.8125rem] leading-normal" />
        <DataAge id={agent.id} report={report} className="mt-1" />
      </div>
      <div className="justify-self-end">
        <Status id={agent.id} report={report} />
      </div>
    </li>
  );
}

/** Weak points of this report. Python writes them, so the LLM cannot leave them out. */
export function Warnings({ warnings, className }: { warnings: string[]; className?: string }) {
  if (warnings.length === 0) return null;
  return (
    <Panel title="Keep in mind" aside={<Tags names={["Rules"]} />} className={className}>
      <ul className="list-disc gap-x-10 pl-4 text-sm text-muted-foreground lg:columns-2 [&>li]:mb-1.5 [&>li]:break-inside-avoid">
        {warnings.map((text) => (
          <li key={text}>{asSentence(describeWarning(text))}</li>
        ))}
      </ul>
    </Panel>
  );
}

type StartPanelProps = {
  title: string;
  text: string;
  /** Without a button it makes no sense to try again. */
  button: string | null;
  isProblem?: boolean;
  onStart: () => void;
};

/** Shown instead of a report: nobody has asked for one yet, or it could not start. */
export function StartPanel({ title, text, button, isProblem = false, onStart }: StartPanelProps) {
  // The progress had the focus and is gone now, so the keyboard goes on from here.
  const takeFocus = (panel: HTMLElement | null) => {
    if (isProblem && document.activeElement === document.body) panel?.focus({ preventScroll: true });
  };
  return (
    <section
      ref={takeFocus}
      tabIndex={-1}
      aria-labelledby="start"
      className={cn(
        "glass-panel grid grow animate-rise content-center items-center gap-x-10 gap-y-7 rounded-panel p-5 outline-none max-lg:order-first sm:p-7 xl:grid-cols-[15rem_minmax(0,1fr)]",
        isProblem && "border-l-4 border-l-destructive",
      )}
    >
      <div role={isProblem ? "alert" : undefined}>
        <h2 id="start" className={cn("font-semibold", isProblem ? "text-xl" : "text-title")}>
          {title}
        </h2>
        <p className="mt-3 max-w-[44ch] wrap-anywhere text-muted-foreground">{text}</p>
        {button && (
          <Button className="mt-6 h-12 px-6 text-base font-semibold" onClick={onStart}>
            {button}
          </Button>
        )}
      </div>
      {/* On a phone the price would otherwise be far below. The home page shows the same picture. */}
      <Team className="max-sm:hidden sm:grid-cols-[minmax(0,1fr)_3.25rem_minmax(0,10.5rem)]" />
    </section>
  );
}
