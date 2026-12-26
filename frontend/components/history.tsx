"use client";

import { Direction } from "@/components/direction";
import { Problem } from "@/components/problem";
import { Lines } from "@/components/status";
import { Tags } from "@/components/tags";
import { Panel } from "@/components/ui/glassy-dashboard";
import { getHistory, type PastView } from "@/lib/api";
import { IS_DEMO } from "@/lib/demo";
import { asSentence, formatDay, NO_DATA } from "@/lib/format";
import { areasOf, pastFiguresOf } from "@/lib/history";
import { useAnswer } from "@/lib/use-answer";

/** What earlier live reports of this stock said, and what changed. Python found the changes. */
export function History({ ticker }: { ticker: string }) {
  const { received, retry } = useAnswer(getHistory, ticker);
  if (received && !received.answer.ok) {
    return <Problem heading="h2" title="No history" text={asSentence(received.answer.message)} onRetry={retry} />;
  }
  const history = received?.answer.ok ? received.answer.data : null;
  const [newest, before] = history?.views ?? [];
  return (
    <div className="grid animate-rise items-start gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)]">
      <Panel title="What changed" note="A look back. Not a rating and not a forecast." aside={<Tags names={["Rules"]} />} className="sm:p-6">
        {!history ? (
          <Lines isActive count={4} />
        ) : before ? (
          <>
            <p className="text-sm text-muted-foreground">
              {formatDay(newest.day)}, compared with {formatDay(before.day)}:
            </p>
            <ul className="mt-2 space-y-1.5 text-sm">
              {history.changes.map((line) => (
                <li key={line}>{asSentence(line)}</li>
              ))}
            </ul>
          </>
        ) : (
          <p className="text-sm text-muted-foreground">
            {newest ? "There is one saved report. A comparison needs a second one from another day." : "No live report of this stock has been saved yet."}
          </p>
        )}
      </Panel>
      <Panel
        title="Past reports"
        note={
          IS_DEMO
            ? "Worked out once by the same rules, from the made-up data up to each day. No agent wrote a report then."
            : "The last live report of each day (UTC). Prices are as they were then, not corrected for later splits."
        }
        aside={<Tags names={["Maths", "FinBERT"]} />}
        className="sm:p-6"
      >
        {!history ? (
          <Lines isActive count={6} />
        ) : newest ? (
          <ol className="divide-y divide-(--line)">
            {history.views.map((view) => (
              <PastReport key={view.day} view={view} />
            ))}
          </ol>
        ) : (
          <p className="text-sm text-muted-foreground">Finished live reports appear here. Replayed reports are not saved, because they are old.</p>
        )}
      </Panel>
    </div>
  );
}

function PastReport({ view }: { view: PastView }) {
  return (
    <li className="py-4 first:pt-0 last:pb-0">
      <h3 className="text-sm font-semibold">
        <time dateTime={view.day}>{formatDay(view.day)}</time>
      </h3>
      <dl className="mt-2 grid gap-x-4 gap-y-2 sm:grid-cols-3">
        {areasOf(view).map((area) => (
          <div key={area.name} className="flex items-start justify-between gap-x-3 sm:block">
            <dt className="shrink-0 text-xs leading-5 text-muted-foreground">{area.name}</dt>
            <dd className="flex flex-wrap items-center justify-end gap-x-2 text-sm sm:justify-start">
              <Direction name={area.direction ?? NO_DATA} />
              {area.note && <span className="text-xs text-muted-foreground">{area.note}</span>}
            </dd>
          </div>
        ))}
      </dl>
      <dl className="mt-2.5 flex flex-wrap gap-x-4 gap-y-1 text-xs">
        {pastFiguresOf(view).map((figure) => (
          <div key={figure.label} className="flex gap-1">
            <dt className="text-muted-foreground">{figure.label}</dt>
            <dd className="font-medium">{figure.value}</dd>
          </div>
        ))}
      </dl>
    </li>
  );
}
