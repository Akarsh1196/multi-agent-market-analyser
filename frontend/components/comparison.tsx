import { Direction } from "@/components/direction";
import { Tags } from "@/components/tags";
import { readComparison, sectionsOf } from "@/lib/details";
import { asSentence } from "@/lib/format";
import type { LiveReport } from "@/lib/report";

/** Left: what simple rules found. Right: what the Manager wrote about it. */
export function Comparison({ report }: { report: LiveReport }) {
  const { signals, summary } = readComparison(report.comparison);
  const written = sectionsOf(report.results.manager?.output);
  if (signals.length === 0 && summary.length === 0 && written.length === 0) return null;
  return (
    <section aria-labelledby="comparison" className="rounded-lg border bg-card p-5">
      <h3 id="comparison" className="text-lg font-semibold">
        Where they agree and disagree
      </h3>
      <p className="mt-1 text-sm text-muted-foreground">A direction describes the past. It is not a rating and not a forecast.</p>
      <div className="mt-5 grid gap-8 lg:grid-cols-2">
        <div>
          <Tags names={["Rules"]} />
          <dl className="mt-3 divide-y">
            {signals.map((signal) => (
              <div key={signal.area} className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-1 py-3 first:pt-0">
                <dt className="font-medium">{signal.area}</dt>
                <dd>
                  <Direction name={signal.direction} />
                </dd>
                <dd className="col-span-2 text-sm text-muted-foreground">
                  {asSentence(signal.detail)}
                  {signal.isWeak && " This is weak evidence."}
                </dd>
              </div>
            ))}
          </dl>
          <ul className="mt-2 space-y-1 border-t pt-3">
            {summary.map((line) => (
              <li key={line}>{asSentence(line)}</li>
            ))}
          </ul>
        </div>
        {written.length > 0 && (
          <div>
            <Tags names={["LLM"]} />
            <dl className="mt-3 space-y-4">
              {written.map((section) => (
                <div key={section.name}>
                  <dt className="font-medium">{section.name}</dt>
                  <dd className="mt-1 max-w-[65ch] text-muted-foreground">{section.content}</dd>
                </div>
              ))}
            </dl>
          </div>
        )}
      </div>
    </section>
  );
}
