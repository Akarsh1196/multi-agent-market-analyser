"use client";

import { ExternalLinkIcon } from "lucide-react";
import { domMax, LazyMotion, MotionConfig } from "motion/react";
import * as m from "motion/react-m";
import { useEffect, useRef } from "react";
import { AgentIcon } from "@/components/agent-icon";
import { Direction } from "@/components/direction";
import { HashLink } from "@/components/hash-link";
import { DataAge, failureOf, Lines, Status } from "@/components/status";
import { Tags } from "@/components/tags";
import { Panel } from "@/components/ui/glassy-dashboard";
import { ANALYSTS, type AnalystId } from "@/lib/agents";
import { countLabels, type Figure, figuresOf, type Headline, headlinesOf, sectionsOf, themesOf } from "@/lib/details";
import { asSentence, NO_DATA } from "@/lib/format";
import { type LiveReport, statusOf } from "@/lib/report";
import { cn } from "@/lib/utils";

/** Left the five agents, right the open one: its calculated figures, its answer, and the headlines behind it. */
export function Panels({ report, open }: { report: LiveReport; open: AnalystId }) {
  const agent = ANALYSTS.find((item) => item.id === open)!;
  const link = useRef<HTMLAnchorElement>(null);
  const top = useRef<HTMLSpanElement>(null);

  // On a phone the list is wider than the screen, and the last agent may have been read down to its end.
  useEffect(() => {
    for (const item of [link.current, top.current]) item?.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "instant" });
  }, [open]);

  return (
    <LazyMotion features={domMax} strict>
      <MotionConfig reducedMotion="user" transition={{ duration: 0.28, ease: [0.2, 0.7, 0.2, 1] }}>
        <div className="grid animate-rise grid-cols-1 items-start gap-3 lg:grid-cols-[15rem_minmax(0,1fr)]">
          <nav aria-label="Agents" className="glass-panel rounded-panel p-1.5 lg:sticky lg:top-0">
            <m.ul layoutScroll className="flex gap-1 overflow-x-auto scrollbar-none lg:flex-col">
              {ANALYSTS.map((item) => (
                <li key={item.id} className="relative shrink-0">
                  {item.id === open && <m.span layoutId="open-agent" className="absolute inset-0 rounded-tile bg-(--raised) shadow-sm" />}
                  <HashLink
                    ref={item.id === open ? link : undefined}
                    href={`#${item.id}`}
                    aria-current={item.id === open ? "true" : undefined}
                    className="relative flex h-12 items-center gap-2.5 rounded-tile px-3 text-sm font-medium text-muted-foreground transition-colors hover:text-foreground aria-[current]:text-foreground lg:h-14"
                  >
                    <AgentIcon id={item.id} className="size-5 border-0 bg-transparent shadow-none" />
                    <span className="grow">{item.name}</span>
                    <Status id={item.id} report={report} />
                  </HashLink>
                </li>
              ))}
            </m.ul>
          </nav>
          <div className="relative min-w-0">
            <span ref={top} aria-hidden="true" className="absolute -top-3" />
            <Panel title={agent.name} note={agent.work} aside={<DataAge id={open} report={report} />} className="sm:p-6">
              <m.div key={open} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }}>
                <Details id={open} report={report} />
              </m.div>
            </Panel>
          </div>
        </div>
      </MotionConfig>
    </LazyMotion>
  );
}

function Details({ id, report }: { id: AnalystId; report: LiveReport }) {
  const output = report.results[id]?.output;
  const isFetching = report.sources === null;
  const figures = figuresOf(id, isFetching ? {} : report.data[id]);
  const headlines = id === "news" || id === "sentiment" ? headlinesOf(report.data[id]) : [];
  const failure = failureOf(id, report);
  const status = statusOf(id, report);
  return (
    <div className="flex flex-col gap-8">
      {figures.length > 0 && <Figures figures={figures} by={id === "sentiment" ? ["FinBERT", "Maths"] : ["Maths"]} isFetching={isFetching} />}
      {id === "sentiment" && headlines.length > 0 && <Mood headlines={headlines} />}
      {failure && (
        <p className="text-muted-foreground">
          <span className="font-medium text-foreground">{failure.label}.</span> {asSentence(failure.text)}
          {figures.length > 0 && " The figures above do not come from the LLM, so they are still shown."}
        </p>
      )}
      {output && <Explanation id={id} output={output} />}
      {(status === "waiting" || status === "working") && <ExplanationSkeleton isActive={status === "working"} />}
      {status === "unfinished" && <p className="text-muted-foreground">The report ended before this agent was done.</p>}
      {headlines.length > 0 && <Headlines headlines={headlines} />}
    </div>
  );
}

/** The names are known before the data is there, so each figure appears in its place and moves nothing. */
function Figures({ figures, by, isFetching }: { figures: Figure[]; by: string[]; isFetching: boolean }) {
  return (
    <div>
      <Tags names={by} />
      <dl className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
        {figures.map((figure) => (
          <div key={figure.label} className="rounded-tile border border-(--line) bg-(--inner) px-4 py-3">
            <dt className="text-[0.8125rem] text-muted-foreground">{figure.label}</dt>
            {isFetching ? (
              <dd className={cn("flex animate-pulse items-center", figure.note ? "mt-1 h-12" : "mt-1 h-7")}>
                <span className="h-4 w-20 rounded-sm bg-(--track)" />
                <span className="sr-only">not fetched yet</span>
              </dd>
            ) : (
              <>
                <dd className={cn("mt-1", figure.value === NO_DATA ? "text-muted-foreground" : "text-lg font-semibold tracking-tight")}>{figure.value}</dd>
                {figure.note && <dd className="text-[0.8125rem] text-muted-foreground">{figure.note}</dd>}
              </>
            )}
          </div>
        ))}
      </dl>
    </div>
  );
}

const MOODS: Record<string, string> = { positive: "bg-positive", neutral: "bg-muted-foreground", negative: "bg-negative" };

/** One block for each headline, so everybody sees how few they are. */
function Mood({ headlines }: { headlines: Headline[] }) {
  const counts = countLabels(headlines);
  return (
    <div>
      <h3 className="font-medium">One block for each headline</h3>
      <div aria-hidden="true" className="mt-3 flex max-w-xl gap-1">
        {counts.flatMap(({ label, count }) =>
          Array.from({ length: count }, (_, index) => <span key={label + index} className={cn("h-8 max-w-14 grow rounded-md", MOODS[label])} />),
        )}
      </div>
      <ul className="mt-2.5 flex flex-wrap gap-x-5 gap-y-1 text-sm">
        {counts.map(({ label, count }) => (
          <li key={label} className="flex items-center gap-1.5">
            <Direction name={label} /> <span className="font-semibold">{count}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Explanation({ id, output }: { id: AnalystId; output: { overview: string } & Record<string, unknown> }) {
  const themes = themesOf(output).map((theme) => ({
    name: theme.title,
    content: theme.explanation,
    source: `Headline${theme.headlineNumbers.length === 1 ? "" : "s"} ${theme.headlineNumbers.join(", ")}`,
  }));
  const sections = id === "news" ? themes : sectionsOf(output).map((section) => ({ ...section, source: null }));
  return (
    <div>
      <Tags names={["LLM"]} />
      <p className="mt-3 max-w-[68ch] animate-rise text-lg leading-relaxed">{output.overview}</p>
      <dl className="mt-6 grid gap-x-10 gap-y-5 xl:grid-cols-2">
        {sections.map((section) => (
          <div key={section.name}>
            <dt className="font-medium">{section.name}</dt>
            <dd className="mt-1 max-w-[65ch] text-muted-foreground">{section.content}</dd>
            {section.source && <dd className="mt-1 text-sm text-muted-foreground">{section.source}</dd>}
          </div>
        ))}
      </dl>
    </div>
  );
}

/** Grey lines in the shape of an answer, so that the headlines below hardly move when it arrives. */
function ExplanationSkeleton({ isActive }: { isActive: boolean }) {
  return (
    <div>
      <Lines isActive={isActive} count={4} className="max-w-[68ch] space-y-3.5" />
      <div className="mt-8 grid gap-x-10 gap-y-7 xl:grid-cols-2">
        {["first", "second", "third", "fourth"].map((name) => (
          <Lines key={name} isActive={isActive} count={5} className="max-w-[65ch] space-y-2.5" />
        ))}
      </div>
    </div>
  );
}

function Headlines({ headlines }: { headlines: Headline[] }) {
  return (
    <div>
      <h3 className="font-medium">Headlines this agent used</h3>
      <p className="text-sm text-muted-foreground">The titles are written by the publishers. They are not our opinion or advice.</p>
      <ol className="mt-2 divide-y divide-(--line)">
        {headlines.map((headline) => (
          <li key={headline.number} className="flex gap-3 py-3">
            <span className="w-6 shrink-0 font-mono text-muted-foreground">{headline.number}</span>
            <div className="min-w-0">
              {headline.url ? (
                <a
                  href={headline.url}
                  target="_blank"
                  rel="noopener noreferrer nofollow"
                  className="font-medium wrap-anywhere underline decoration-input underline-offset-4 hover:decoration-foreground"
                >
                  {headline.title}
                  <ExternalLinkIcon aria-hidden="true" className="ml-1.5 inline size-3.5" />
                  <span className="sr-only"> (opens in a new tab)</span>
                </a>
              ) : (
                <p className="font-medium wrap-anywhere">{headline.title}</p>
              )}
              <p className="mt-1 text-sm text-muted-foreground">{[headline.publisher, headline.date].filter(Boolean).join(", ")}</p>
              {headline.label && (
                <p className="mt-1 flex flex-wrap items-center gap-x-2 text-sm">
                  <Direction name={headline.label} />
                  {headline.confidence && <span className="text-muted-foreground">FinBERT&apos;s own confidence: {headline.confidence}</span>}
                </p>
              )}
              {headline.badParts && headline.badParts.length > 0 && (
                <p className="mt-1 text-sm text-muted-foreground">
                  Bad news inside: {headline.badParts.map((part) => `“${part}”`).join(", ")}
                </p>
              )}
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
