"use client";

import { BotIcon, ChartCandlestickIcon, GitCompareArrowsIcon, HistoryIcon, LayoutDashboardIcon, ScaleIcon } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { DidYouMean } from "@/components/did-you-mean";
import { Overview, StartPanel, Warnings } from "@/components/overview";
import { PriceCard } from "@/components/price-card";
import { Problem } from "@/components/problem";
import { Dock, type DockItem, Stage } from "@/components/ui/glassy-dashboard";
import { AGENT_IDS } from "@/lib/agents";
import { getPrices, getStock, type PriceHistory, type StartedReport, type Stock } from "@/lib/api";
import { asSentence, describeAge, exchangeName } from "@/lib/format";
import { DEFAULT_MONTHS } from "@/lib/prices";
import { comparePath } from "@/lib/ticker";
import { countFailed, countFinished, type LiveReport } from "@/lib/report";
import { useAnswer } from "@/lib/use-answer";
import { useDebate } from "@/lib/use-debate";
import { useReport } from "@/lib/use-report";
import { cn } from "@/lib/utils";
import { readHash, useHash } from "@/lib/view";

// The overview does not need these, so their code is loaded while the agents work and not with the page.
const loadParts = [
  () => import("@/components/price-chart").then((file) => file.PriceChart),
  () => import("@/components/panels").then((file) => file.Panels),
  () => import("@/components/comparison").then((file) => file.Comparison),
  () => import("@/components/history").then((file) => file.History),
  () => import("@/components/debate").then((file) => file.DebatePanel),
] as const;
const loading = () => <div className="glass-panel h-96 animate-pulse rounded-panel" />;
const PriceChart = dynamic(loadParts[0], { loading });
const Panels = dynamic(loadParts[1], { loading });
const Comparison = dynamic(loadParts[2], { loading });
const History = dynamic(loadParts[3], { loading });
const DebatePanel = dynamic(loadParts[4], { loading });

const PARTS: DockItem[] = [
  { href: "#overview", label: "Overview", icon: LayoutDashboardIcon },
  { href: "#price", label: "Price", icon: ChartCandlestickIcon },
  { href: "#agents", label: "Agents", icon: BotIcon },
  { href: "#agreement", label: "Agreement", icon: ScaleIcon },
  { href: "#history", label: "History", icon: HistoryIcon },
];

const HEADINGS: Record<number, string> = {
  0: "The analysis server can't be reached",
  400: "That is not a ticker",
  404: "We can't find this stock",
  429: "Too many requests",
  503: "Yahoo Finance can't be reached",
};
const WORTH_RETRYING = [0, 429, 500, 503];

export function StockSkeleton() {
  return (
    <Stage>
      <div role="status" className="animate-pulse">
        <span className="sr-only">Loading the company</span>
        <div className="h-10 w-full max-w-md rounded-md bg-(--track)" />
        <div className="mt-3 h-5 w-full max-w-xs rounded-md bg-(--track)" />
        <div className="mt-6 grid gap-3 md:grid-cols-2 xl:grid-cols-[1.05fr_1fr_1.05fr]">
          {["", "", "max-xl:hidden"].map((className, index) => (
            <div key={index} className={cn("glass-panel h-66 rounded-panel", className)} />
          ))}
        </div>
      </div>
    </Stage>
  );
}

/** ticker is null if the address does not hold a valid one. */
export function StockView({ ticker }: { ticker: string | null }) {
  if (!ticker) {
    return (
      <Stage>
        <Problem title={HEADINGS[400]} text="Search for the name of the company in the bar above." className="max-w-2xl" />
      </Stage>
    );
  }
  // A new key starts again from the loading state.
  return <LoadedStock key={ticker} ticker={ticker} />;
}

function LoadedStock({ ticker }: { ticker: string }) {
  // Both at the same time: the chart does not have to wait for the name of the company.
  const { received, retry } = useAnswer(getStock, ticker);
  const prices = useAnswer(getPrices, ticker);

  if (!received) return <StockSkeleton />;
  const { answer, receivedAt } = received;
  const retryAll = () => [retry, prices.retry].forEach((again) => again());
  if (!answer.ok) {
    return (
      <Stage>
        <Problem
          ticker={ticker}
          title={HEADINGS[answer.status] ?? "Something went wrong"}
          text={asSentence(answer.message)}
          onRetry={WORTH_RETRYING.includes(answer.status) ? retryAll : undefined}
          className="max-w-2xl"
        >
          {answer.status === 404 && <DidYouMean ticker={ticker} />}
        </Problem>
      </Stage>
    );
  }
  return <Workspace stock={answer.data} receivedAt={receivedAt} prices={prices} />;
}

type WorkspaceProps = { stock: Stock; receivedAt: number; prices: ReturnType<typeof useAnswer<PriceHistory>> };

/** The window of one stock. The report and the time range live here, so they stay when another part is opened. */
function Workspace({ stock, receivedAt, prices }: WorkspaceProps) {
  const { report, start } = useReport(stock.ticker);
  const debate = useDebate(report.started?.id ?? null);
  const [months, setMonths] = useState<number | null>(DEFAULT_MONTHS);
  const { view, agent } = readHash(useHash());
  const status = useRef<HTMLDivElement>(null);
  const isIdle = report.step === "idle";
  const problem = describeProblem(report);
  const isEmpty = isIdle || (problem !== null && !report.sources); // there is nothing to show yet

  useEffect(() => {
    if (!isIdle) Promise.all(loadParts.map((load) => load())).catch(() => {}); // if this fails, it is tried again when they open
  }, [isIdle]);

  function startReport() {
    // The pressed button disappears, so the keyboard goes on from the progress of the report.
    flushSync(start);
    status.current?.focus({ preventScroll: true });
  }

  const price = { received: prices.received, onRetry: prices.retry, months, onMonthsChange: setMonths };
  const startPanel = problem ? (
    <StartPanel title={problem.title} text={problem.text} button={problem.canRetry ? "Start again" : null} isProblem onStart={startReport} />
  ) : (
    <StartPanel
      title="No report yet"
      text="Five agents study this stock and the Manager sums it up. It can take half a minute."
      button="Start the report"
      onStart={startReport}
    />
  );
  return (
    <Stage view={view} dock={<Dock label="Parts of the report" items={PARTS} current={`#${view}`} />}>
      <header className="mb-5 flex animate-rise flex-wrap items-end justify-between gap-x-10 gap-y-4">
        <div className="min-w-0 flex-[1_1_24rem]">
          <h1 className="text-title font-bold">{stock.name}</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            <span className="mr-2 font-mono font-medium text-foreground">{stock.ticker}</span>
            {[stock.exchange && exchangeName(stock.exchange), stock.currency].filter(Boolean).join(", ")}
            <span className="block sm:ml-3 sm:inline">
              Source: {stock.source}, <time dateTime={stock.fetched_at} className="whitespace-nowrap">{describeAge(stock.fetched_at, receivedAt)}</time>
            </span>
          </p>
          <Link href={comparePath(stock.ticker)} className="mt-1 inline-flex min-h-6 items-center gap-1.5 rounded-md text-sm font-medium underline underline-offset-4">
            <GitCompareArrowsIcon aria-hidden="true" className="size-4" />
            Compare with another stock
          </Link>
        </div>
        {!isEmpty && (
          <div ref={status} tabIndex={-1} role="group" aria-label="Report" className="w-full outline-none sm:w-72">
            <Progress report={report} />
          </div>
        )}
      </header>
      {problem && !isEmpty && (
        <Problem heading="h2" title={problem.title} text={problem.text} retryLabel="Start again" onRetry={problem.canRetry ? startReport : undefined} className="mb-3" />
      )}

      {view === "overview" &&
        (isEmpty ? (
          <div className="grid grow gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)] xl:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
            <PriceCard {...price} className="animate-rise" />
            {startPanel}
          </div>
        ) : (
          <Overview report={report} price={<PriceCard {...price} className="animate-rise" />} />
        ))}
      {view === "price" && <PriceChart {...price} />}
      {view === "agents" && (isEmpty ? startPanel : <Panels report={report} open={agent} />)}
      {view === "agreement" &&
        (isEmpty ? (
          startPanel
        ) : (
          <div className="grid gap-3">
            <Comparison report={report} />
            <DebatePanel report={report} {...debate} />
            <Warnings warnings={report.warnings} className="animate-rise" />
          </div>
        ))}
      {/* A new key asks again when a report is finished, because it is in the history then. */}
      {view === "history" && <History key={String(report.step === "done")} ticker={stock.ticker} />}
    </Stage>
  );
}

function describeProgress(report: LiveReport) {
  if (report.step === "starting") return "Starting the report";
  if (report.step === "running" && !report.isConnected) return report.sources ? "Connection lost, trying again" : "Connecting";
  if (report.step === "running" && !report.sources) return "Fetching prices, figures and headlines";
  const failed = countFailed(report);
  return `${countFinished(report)} of ${AGENT_IDS.length} agents finished${failed ? `, ${failed} without a result` : ""}`;
}

/** Is this report new? */
function describeOrigin({ mode, reused }: StartedReport) {
  if (mode === "demo") return "A made-up company. The real agents wrote this report earlier, and it is played again.";
  if (mode === "replay") return "This is a saved report, played again. Nothing in it was written or fetched just now.";
  if (reused) return "Somebody asked for this stock less than half an hour ago, so you see that report.";
  return "Written for this request. Every source says how old its data is.";
}

/** One piece of the line for each agent. The last one is the Manager, in its own colour. */
function Progress({ report }: { report: LiveReport }) {
  const finished = countFinished(report);
  return (
    <>
      <p role="status" className="text-sm font-medium">
        {describeProgress(report)}
      </p>
      <div aria-hidden="true" className="mt-2 grid grid-cols-6 gap-1">
        {AGENT_IDS.map((id, index) => (
          <div key={id} className="h-1.5 overflow-hidden rounded-full bg-(--track)">
            {index < finished && <div className={cn("h-full origin-left animate-grow rounded-full", id === "manager" ? "bg-primary" : "bg-(--mark)")} />}
          </div>
        ))}
      </div>
      {/* Its two lines are kept free from the start, so that nothing below moves when it arrives. */}
      <p className="mt-2 min-h-8 text-xs text-muted-foreground">{report.started && describeOrigin(report.started)}</p>
    </>
  );
}

const PROBLEM_TITLES: Record<number, string> = {
  0: "The analysis server can't be reached",
  404: "No report for this stock",
  429: "The report limit is reached",
  503: "Yahoo Finance can't be reached",
};
const NO_RETRY = [400, 404];

/** Why a report stopped, in words for a visitor. */
function describeProblem({ problem }: LiveReport) {
  if (!problem) return null;
  return {
    title: problem.status === null ? "The report stopped early" : (PROBLEM_TITLES[problem.status] ?? "The report could not start"),
    text: asSentence(problem.message),
    canRetry: problem.status === null || !NO_RETRY.includes(problem.status),
  };
}
