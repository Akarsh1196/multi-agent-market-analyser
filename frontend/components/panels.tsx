"use client";

import { ExternalLinkIcon } from "lucide-react";
import { domMax, LazyMotion, MotionConfig } from "motion/react";
import * as m from "motion/react-m";
import { Tabs } from "radix-ui";
import { useState } from "react";
import { Direction } from "@/components/direction";
import { Tags } from "@/components/tags";
import { ANALYSTS, type AnalystId } from "@/lib/agents";
import { type Figure, figuresOf, type Headline, headlinesOf, sectionsOf, themesOf } from "@/lib/details";
import { asSentence, NO_DATA } from "@/lib/format";
import { describeFailure, type LiveReport } from "@/lib/report";
import { cn } from "@/lib/utils";

/** One panel per agent: the calculated figures, the explanation, and the headlines behind it. */
export function Panels({ report }: { report: LiveReport }) {
  const [{ id: open, from }, setOpen] = useState<{ id: AnalystId; from: number }>({ id: ANALYSTS[0].id, from: 0 });

  function change(id: string) {
    const place = (name: string) => ANALYSTS.findIndex((agent) => agent.id === name);
    // The new panel comes from the side where its tab is.
    setOpen({ id: id as AnalystId, from: place(id) > place(open) ? 24 : -24 });
  }

  return (
    <section aria-labelledby="details">
      <h3 id="details" className="text-lg font-semibold">
        Details from each agent
      </h3>
      <LazyMotion features={domMax} strict>
        <MotionConfig reducedMotion="user" transition={{ duration: 0.25, ease: [0.2, 0.7, 0.2, 1] }}>
          <Tabs.Root value={open} onValueChange={change} className="mt-3 overflow-hidden rounded-lg border bg-card">
            <Tabs.List asChild aria-labelledby="details">
              <m.div layoutScroll className="flex overflow-x-auto border-b px-1 max-sm:justify-between sm:px-2">
                {ANALYSTS.map((agent) => (
                  <Tabs.Trigger
                    key={agent.id}
                    value={agent.id}
                    // On a very narrow phone the last tab is partly hidden.
                    onFocus={(event) => event.currentTarget.scrollIntoView({ block: "nearest", inline: "nearest" })}
                    className="relative h-12 shrink-0 cursor-pointer px-1 text-[0.8125rem] font-medium text-muted-foreground -outline-offset-2 transition-colors hover:text-foreground data-[state=active]:text-foreground sm:px-3 sm:text-base"
                  >
                    {agent.name}
                    {agent.id === open && <m.span layoutId="open-tab" className="absolute inset-x-0 bottom-0 h-0.75 bg-primary" />}
                  </Tabs.Trigger>
                ))}
              </m.div>
            </Tabs.List>
            {ANALYSTS.map((agent) => (
              <Tabs.Content key={agent.id} value={agent.id} className="p-5 -outline-offset-2">
                <m.div initial={from !== 0 && { opacity: 0, x: from }} animate={{ opacity: 1, x: 0 }}>
                  <Panel id={agent.id} report={report} />
                </m.div>
              </Tabs.Content>
            ))}
          </Tabs.Root>
        </MotionConfig>
      </LazyMotion>
    </section>
  );
}

function Panel({ id, report }: { id: AnalystId; report: LiveReport }) {
  const result = report.results[id];
  const data = report.data[id];
  const figures = figuresOf(id, data);
  const headlines = id === "news" || id === "sentiment" ? headlinesOf(data) : [];
  const failure = result?.ok === false ? describeFailure(result.error ?? "") : null;
  return (
    <div className="flex flex-col gap-8">
      {figures.length > 0 && <Figures figures={figures} by={id === "sentiment" ? ["FinBERT", "Maths"] : ["Maths"]} />}
      {failure && (
        <p className="text-muted-foreground">
          <span className="font-medium text-foreground">{failure.label}.</span> {asSentence(failure.text)}
          {figures.length > 0 && " The figures above do not come from the LLM, so they are still shown."}
        </p>
      )}
      {result?.output && <Explanation id={id} output={result.output} />}
      {headlines.length > 0 && <Headlines headlines={headlines} />}
    </div>
  );
}

function Figures({ figures, by }: { figures: Figure[]; by: string[] }) {
  return (
    <div>
      <Tags names={by} />
      <dl className="mt-3 grid gap-x-8 sm:grid-cols-2 lg:grid-cols-3">
        {figures.map((figure) => (
          <div key={figure.label} className="border-b py-3">
            <dt className="text-sm text-muted-foreground">{figure.label}</dt>
            <dd className={cn("mt-0.5", figure.value === NO_DATA ? "text-muted-foreground" : "text-lg font-semibold")}>{figure.value}</dd>
            {figure.note && <dd className="text-sm text-muted-foreground">{figure.note}</dd>}
          </div>
        ))}
      </dl>
    </div>
  );
}

function Explanation({ id, output }: { id: AnalystId; output: Record<string, unknown> }) {
  const themes = themesOf(output).map((theme) => ({
    name: theme.title,
    content: theme.explanation,
    source: `Headline${theme.headlineNumbers.length === 1 ? "" : "s"} ${theme.headlineNumbers.join(", ")}`,
  }));
  const sections = id === "news" ? themes : sectionsOf(output).map((section) => ({ ...section, source: null }));
  return (
    <div>
      <Tags names={["LLM"]} />
      <dl className="mt-3 grid gap-x-10 gap-y-5 lg:grid-cols-2">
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

function Headlines({ headlines }: { headlines: Headline[] }) {
  return (
    <div>
      <h4 className="font-medium">Headlines this agent used</h4>
      <p className="text-sm text-muted-foreground">The titles are written by the publishers. They are not our opinion or advice.</p>
      <ol className="mt-2 divide-y">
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
