"use client";

import { CheckIcon, CircleDashedIcon, LoaderCircleIcon, MinusIcon, TriangleAlertIcon } from "lucide-react";
import dynamic from "next/dynamic";
import { useEffect, useReducer, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { Problem } from "@/components/problem";
import { Tags } from "@/components/tags";
import { Button } from "@/components/ui/button";
import { AGENT_IDS, type AgentId, ANALYSTS, MANAGER } from "@/lib/agents";
import { asSentence, describeAge, isOld } from "@/lib/format";
import {
  type AgentStatus, countFailed, countFinished, describeFailure, describeWarning, followReport, IDLE, isWanted, type LiveReport as Report, STARTING, statusOf, update,
} from "@/lib/report";
import { cn } from "@/lib/utils";

// Only a finished report needs these, so their code is loaded while the agents work and not with the page.
const loadComparison = () => import("@/components/comparison").then((file) => file.Comparison);
const loadPanels = () => import("@/components/panels").then((file) => file.Panels);
const Comparison = dynamic(loadComparison);
const Panels = dynamic(loadPanels);

const PROBLEM_TITLES: Record<number, string> = {
  0: "The analysis server can't be reached",
  404: "No report for this stock",
  429: "The report limit is reached",
  503: "Yahoo Finance can't be reached",
};
const NO_RETRY = [400, 404];

export function LiveReport({ ticker }: { ticker: string }) {
  const [report, change] = useReducer(update, ticker, (name) => (isWanted(name) ? STARTING : IDLE));
  const heading = useRef<HTMLHeadingElement>(null);
  const [run, setRun] = useState(report.step === "starting" ? 1 : 0);

  // Next.js keeps a page that was left and runs its effects again when the visitor comes back. A report that is over
  // must not start again then. One that was still running is followed further, because the API reuses it.
  const isOver = report.step === "done" || report.step === "stopped";
  useEffect(() => {
    if (run === 0 || isOver) return;
    // If this fails, the page tries again when it shows them.
    Promise.all([loadComparison(), loadPanels()]).catch(() => {});
    return followReport(ticker, change);
  }, [ticker, run, isOver]);

  function start() {
    // The pressed button disappears, so the keyboard goes on from the heading of the report.
    flushSync(() => {
      change({ type: "start" });
      setRun(run + 1);
    });
    heading.current?.focus({ preventScroll: true });
  }

  if (report.step === "idle") {
    return (
      <div className="max-w-2xl rounded-lg border bg-card p-5">
        <h2 className="text-xl font-semibold">Report</h2>
        <p className="mt-1 text-muted-foreground">Five agents study this stock and the Manager sums it up. It can take half a minute.</p>
        <Button className="mt-4 h-11 px-5 text-base font-semibold" onClick={start}>
          Start the report
        </Button>
      </div>
    );
  }

  const { problem } = report;
  const canRetry = problem?.status == null || !NO_RETRY.includes(problem.status);
  return (
    <section aria-labelledby="report" className="flex flex-col gap-5">
      <div>
        <h2 id="report" ref={heading} tabIndex={-1} className="text-xl font-semibold outline-none">
          Report
        </h2>
        {!problem && <Progress report={report} />}
        {report.started?.mode === "replay" && (
          <p className="mt-3 text-sm text-muted-foreground">
            This is a saved report, played again. Nothing in it was written or fetched just now.
          </p>
        )}
      </div>
      {problem && (
        <Problem
          heading="h2"
          title={problem.status === null ? "The report stopped early" : (PROBLEM_TITLES[problem.status] ?? "The report could not start")}
          text={asSentence(problem.message)}
          retryLabel="Start again"
          onRetry={canRetry ? start : undefined}
        />
      )}
      {(!problem || report.started) && (
        <>
          <AgentCard id={MANAGER.id} name={MANAGER.name} by={MANAGER.by} report={report} />
          <ul className="grid gap-5 md:grid-cols-2 lg:grid-cols-6">
            {ANALYSTS.map((agent, index) => (
              <li key={agent.id} className={cn("flex", index < 3 ? "lg:col-span-2" : "lg:col-span-3")}>
                <AgentCard id={agent.id} name={agent.name} by={agent.by} report={report} />
              </li>
            ))}
          </ul>
        </>
      )}
      {report.step === "done" && <Comparison report={report} />}
      {report.warnings.length > 0 && (
        <div className="rounded-lg border border-l-4 border-l-mixed bg-card p-5">
          <h3 className="font-semibold">Keep in mind</h3>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-muted-foreground">
            {report.warnings.map((text) => (
              <li key={text}>{asSentence(describeWarning(text))}</li>
            ))}
          </ul>
        </div>
      )}
      {report.step === "done" && <Panels report={report} />}
    </section>
  );
}

function Progress({ report }: { report: Report }) {
  const finished = countFinished(report);
  const total = AGENT_IDS.length;
  const failed = countFailed(report);
  let text = `${finished} of ${total} agents finished${failed ? `, ${failed} without a result` : ""}`;
  if (report.step === "starting") text = "Starting the report";
  else if (report.step === "running" && !report.isConnected) text = report.sources ? "Connection lost, trying again" : "Connecting";
  else if (report.step === "running" && !report.sources) text = "Fetching prices, figures and headlines";
  return (
    <>
      <p role="status" className="mt-1 text-muted-foreground">
        {text}
      </p>
      <div aria-hidden="true" className="mt-3 h-1 overflow-hidden rounded-full bg-muted">
        <div
          className="h-full origin-left bg-primary transition-transform duration-500 ease-out"
          style={{ transform: `scaleX(${finished / total})` }}
        />
      </div>
    </>
  );
}

const STATUS: Record<AgentStatus, { label: string; icon: typeof CheckIcon; className: string }> = {
  waiting: { label: "Waiting", icon: CircleDashedIcon, className: "text-muted-foreground" },
  working: { label: "Working", icon: LoaderCircleIcon, className: "text-foreground [&_svg]:animate-spin" },
  done: { label: "Done", icon: CheckIcon, className: "text-positive" },
  failed: { label: "Failed", icon: TriangleAlertIcon, className: "text-negative" },
  unfinished: { label: "Not finished", icon: MinusIcon, className: "text-muted-foreground" },
};

type AgentCardProps = { id: AgentId; name: string; by: readonly string[]; report: Report };

function AgentCard({ id, name, by, report }: AgentCardProps) {
  const isManager = id === "manager";
  const status = statusOf(id, report);
  const { icon: Icon, label, className } = STATUS[status];
  const result = report.results[id];
  const failure = result?.ok === false ? describeFailure(result.error ?? "") : null;
  const source = report.sources?.[id];
  const [hasGlowed, setHasGlowed] = useState(false); // otherwise it glows again when the visitor comes back to the page
  return (
    <article
      aria-busy={status === "working"}
      onAnimationEnd={(event) => event.animationName === "finish" && setHasGlowed(true)}
      className={cn("flex w-full flex-col rounded-lg border bg-card p-5", status === "done" && !hasGlowed && "animate-finish", isManager ? "min-h-112 border-t-4 border-t-primary sm:min-h-72" : "min-h-84")}
    >
      <header className="flex items-center justify-between gap-3">
        <h3 className="text-lg font-semibold">{name}</h3>
        <span key={status} className={cn("flex items-center gap-1.5 text-sm font-medium", result && "animate-in fade-in zoom-in-75 duration-300", className)}>
          <Icon aria-hidden="true" className="size-4" />
          {failure?.label ?? label}
        </span>
      </header>
      <div className="grow py-4">
        {result?.output && (
          <p className={cn("animate-rise", isManager && "max-w-[72ch] sm:text-lg")}>{result.output.overview}</p>
        )}
        {failure && <p className="animate-rise text-muted-foreground">{asSentence(failure.text)}</p>}
        {status === "unfinished" && <p className="text-muted-foreground">The report ended before this agent was done.</p>}
        {isManager && status === "waiting" && <p className="mb-4 text-muted-foreground">Starts when all five agents are finished.</p>}
        {(status === "waiting" || status === "working") && <TextSkeleton isActive={status === "working"} />}
      </div>
      <footer className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <Tags names={by} />
        {source?.fetched_at && (
          <p className="text-xs text-muted-foreground">
            {source.source}, <time dateTime={source.fetched_at}>{describeAge(source.fetched_at, report.startedAt)}</time>
            {isOld(source.fetched_at, report.startedAt) && (
              <span className="ml-1.5 rounded-sm border border-input px-1.5 py-0.5 font-medium text-foreground">Old data</span>
            )}
          </p>
        )}
      </footer>
    </article>
  );
}

function TextSkeleton({ isActive }: { isActive: boolean }) {
  return (
    <div aria-hidden="true" className={cn("space-y-2.5", isActive && "animate-pulse")}>
      {["w-full", "w-11/12", "w-full", "w-2/3"].map((width, index) => (
        <div key={index} className={cn("h-4 max-w-[72ch] rounded-sm bg-muted", width)} />
      ))}
    </div>
  );
}
