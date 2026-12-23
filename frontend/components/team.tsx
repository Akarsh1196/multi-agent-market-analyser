import { Tags } from "@/components/tags";
import { ANALYSTS, MANAGER } from "@/lib/agents";

export function Team() {
  return (
    <section aria-labelledby="team">
      <h2 id="team" className="text-title font-semibold">
        How a report is made
      </h2>
      <p className="mt-3 max-w-[62ch] text-muted-foreground">
        Python does the maths, never the AI. FinBERT is a small model that scores the wording of headlines. The LLM only
        explains the results in plain English, and it can still be wrong.
      </p>

      <ul className="mt-8 grid gap-px overflow-hidden rounded-lg border bg-border lg:grid-cols-5">
        {ANALYSTS.map((agent) => (
          <li key={agent.id} className="flex flex-col gap-2 bg-card p-5">
            <h3 className="text-lg font-semibold">{agent.name}</h3>
            <p className="grow text-sm text-muted-foreground">{agent.work}</p>
            <Tags names={agent.by} />
          </li>
        ))}
      </ul>

      <svg viewBox="0 0 100 20" preserveAspectRatio="none" aria-hidden="true" className="h-10 w-full animate-flow text-input lg:h-16">
        {[10, 30, 50, 70, 90].map((x) => (
          <path
            key={x}
            d={`M${x} 0C${x} 13 50 7 50 20`}
            vectorEffect="non-scaling-stroke"
            className="fill-none stroke-current max-lg:not-[:nth-child(3)]:hidden"
          />
        ))}
      </svg>

      <div className="mx-auto flex max-w-xl flex-col gap-2 rounded-lg border border-t-4 border-t-primary bg-card p-5">
        <h3 className="text-lg font-semibold">{MANAGER.name}</h3>
        <p className="text-sm text-muted-foreground">
          Simple rules find where the five agree and disagree. The Manager then writes one summary, with the weak points of
          the report next to it.
        </p>
        <Tags names={MANAGER.by} />
      </div>
    </section>
  );
}
