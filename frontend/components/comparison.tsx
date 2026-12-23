import { Direction } from "@/components/direction";
import { Lines } from "@/components/status";
import { Tags } from "@/components/tags";
import { Panel } from "@/components/ui/glassy-dashboard";
import { readComparison, sectionsOf } from "@/lib/details";
import { asSentence, NO_DATA } from "@/lib/format";
import { type LiveReport, statusOf } from "@/lib/report";

/** Left: what simple rules found. Right: what the Manager wrote about it. */
export function Comparison({ report }: { report: LiveReport }) {
  const { signals, summary } = readComparison(report.comparison);
  const written = sectionsOf(report.results.manager?.output);
  const status = statusOf("manager", report);
  return (
    <div className="grid animate-rise gap-3 lg:grid-cols-2">
      <Panel title="What the rules found" note="A direction describes the past. It is not a rating and not a forecast." aside={<Tags names={["Rules"]} />} className="sm:p-6">
        {signals.length === 0 && summary.length === 0 && (report.sources ? <p className="text-muted-foreground">{NO_DATA}</p> : <Lines isActive count={6} />)}
        <dl className="divide-y divide-(--line)">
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
        {summary.length > 0 && (
          <ul className="mt-2 space-y-1.5 rounded-tile bg-(--inner) px-4 py-3 text-sm">
            {summary.map((line) => (
              <li key={line}>{asSentence(line)}</li>
            ))}
          </ul>
        )}
      </Panel>
      <Panel title="What the Manager wrote" note="The LLM explains the rules and the five answers in plain words." aside={<Tags names={["LLM"]} />} className="sm:p-6">
        {status === "waiting" || status === "working" ? (
          <Lines isActive={status === "working"} count={8} />
        ) : written.length > 0 ? (
          <dl className="space-y-5">
            {written.map((section) => (
              <div key={section.name}>
                <dt className="font-medium">{section.name}</dt>
                <dd className="mt-1 max-w-[65ch] text-muted-foreground">{section.content}</dd>
              </div>
            ))}
          </dl>
        ) : (
          <p className="text-muted-foreground">The Manager has no answer for this report.</p>
        )}
      </Panel>
    </div>
  );
}
