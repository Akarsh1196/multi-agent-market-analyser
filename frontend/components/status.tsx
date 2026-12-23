import { CheckIcon, CircleDashedIcon, LoaderCircleIcon, MinusIcon, TriangleAlertIcon } from "lucide-react";
import { asSentence, describeAge, isOld } from "@/lib/format";
import { type AgentStatus, describeFailure, type LiveReport, statusOf } from "@/lib/report";
import type { AgentId } from "@/lib/agents";
import { cn } from "@/lib/utils";

const STATUS: Record<AgentStatus, { label: string; icon: typeof CheckIcon; className: string }> = {
  waiting: { label: "Waiting", icon: CircleDashedIcon, className: "text-muted-foreground" },
  working: { label: "Working", icon: LoaderCircleIcon, className: "text-foreground [&_svg]:animate-spin" },
  done: { label: "Done", icon: CheckIcon, className: "text-positive" },
  failed: { label: "Failed", icon: TriangleAlertIcon, className: "text-negative" },
  unfinished: { label: "Not finished", icon: MinusIcon, className: "text-muted-foreground" },
};

export function failureOf(id: AgentId, report: LiveReport) {
  const result = report.results[id];
  return result?.ok === false ? describeFailure(result.error ?? "") : null;
}

/** Always an icon and a word, never only a colour. */
export function Status({ id, report }: { id: AgentId; report: LiveReport }) {
  const status = statusOf(id, report);
  const { icon: Icon, label, className } = STATUS[status];
  return (
    <span
      key={status}
      className={cn(
        "inline-flex shrink-0 items-center gap-1.5 rounded-full bg-[color-mix(in_oklab,currentColor_11%,transparent)] py-1 pr-2.5 pl-2 text-xs font-semibold whitespace-nowrap",
        (status === "done" || status === "failed") && "animate-in fade-in zoom-in-75 duration-300",
        className,
      )}
    >
      <Icon aria-hidden="true" className="size-3.5" />
      {failureOf(id, report)?.label ?? label}
    </span>
  );
}

/** What an agent says in short: its overview, why it has none, or grey lines while it works. */
export function ShortAnswer({ id, report, className }: { id: AgentId; report: LiveReport; className?: string }) {
  const status = statusOf(id, report);
  const failure = failureOf(id, report);
  const overview = report.results[id]?.output?.overview;
  if (status === "waiting" || status === "working") return <Lines isActive={status === "working"} />;
  return <p className={cn("animate-rise", className)}>{overview ?? (failure ? asSentence(failure.text) : "The report ended before this agent was done.")}</p>;
}

export function Lines({ isActive, count = 2, className }: { isActive: boolean; count?: number; className?: string }) {
  return (
    <div aria-hidden="true" className={cn("space-y-2", isActive && "animate-pulse", className)}>
      {Array.from({ length: count }, (_, index) => (
        <div key={index} className={cn("h-3.5 rounded-sm bg-(--track)", index === count - 1 ? "w-2/3" : "w-full")} />
      ))}
    </div>
  );
}

/** Every figure and text shows where its data comes from and how old it is. */
export function DataAge({ id, report, className }: { id: AgentId; report: LiveReport; className?: string }) {
  const source = report.sources?.[id];
  if (report.sources && !source?.fetched_at) return null;
  const line = cn("min-h-4.75 text-xs text-muted-foreground", className); // as high as with the mark "Old data"
  if (!source) return <p aria-hidden="true" className={cn("w-64", line)} />; // not known yet, but its place is kept free
  return (
    <p className={line}>
      {source.source}, <time dateTime={source.fetched_at}>{describeAge(source.fetched_at, report.startedAt)}</time>
      {isOld(source.fetched_at, report.startedAt) && (
        <span className="ml-1.5 inline-block rounded-sm border border-input px-1.5 font-medium text-foreground">Old data</span>
      )}
    </p>
  );
}
