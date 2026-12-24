import { ArrowDownRightIcon, ArrowUpRightIcon, ExternalLinkIcon, ScaleIcon } from "lucide-react";
import { useEffect, useRef } from "react";
import { Lines } from "@/components/status";
import { Tags } from "@/components/tags";
import { Button } from "@/components/ui/button";
import { Panel } from "@/components/ui/glassy-dashboard";
import { type Argument, type Debate, type Fact, type Side, SIDES } from "@/lib/debate";
import { asSentence } from "@/lib/format";
import { describeFailure, type LiveReport } from "@/lib/report";
import { cn } from "@/lib/utils";

const NAMES = { bull: "The Bull", bear: "The Bear" };
const NOTES = { bull: "Argues for the company.", bear: "Argues against the company." };
const STRONGER = { bull: "The Bull has the stronger evidence", bear: "The Bear has the stronger evidence", even: "Both sides are about equally well supported" };
const NO_RETRY = [404]; // the report is gone, or the replay has no saved debate

type Props = { report: LiveReport; debate: Debate; onStart: () => void };

/** Two agents argue about the finished report. It costs LLM requests, so only the button starts it. */
export function DebatePanel({ report, debate, onStart }: Props) {
  const area = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (window.location.hash !== "#debate") return;
    // One frame later, because the window goes to its top when another part is opened.
    const frame = requestAnimationFrame(() => area.current?.scrollIntoView({ block: "start", behavior: "instant" }));
    return () => cancelAnimationFrame(frame);
  }, []);

  function start() {
    area.current?.focus({ preventScroll: true }); // the pressed button disappears
    onStart();
  }

  const canStart = report.step === "done" && Boolean(report.results.manager?.ok);
  return (
    <div ref={area} tabIndex={-1} role="group" aria-label="Bull vs Bear" className="grid scroll-mt-3 animate-rise gap-3 outline-none">
      {debate.step === "idle" || debate.step === "stopped" ? (
        <Invitation debate={debate} canStart={canStart} onStart={start} />
      ) : (
        <>
          <Decision debate={debate} />
          <div className="grid items-start gap-3 lg:grid-cols-2">
            {SIDES.map((side) => (
              <SidePanel key={side} side={side} debate={debate} />
            ))}
          </div>
        </>
      )}
    </div>
  );
}

function Invitation({ debate: { problem }, canStart, onStart }: { debate: Debate; canStart: boolean; onStart: () => void }) {
  const canRetry = !problem || !NO_RETRY.includes(problem.status ?? 0);
  return (
    <Panel title="Bull vs Bear" note="Two agents argue about this report, and the Manager weighs their evidence." aside={<Tags names={["LLM"]} />} className="sm:p-6">
      {problem ? (
        <p role="alert" className="max-w-[65ch]">
          <span className="font-medium">There is no debate.</span> {asSentence(problem.message)}
        </p>
      ) : (
        <p className="max-w-[65ch] text-muted-foreground">
          The Bull looks for what speaks for the company, the Bear for what speaks against it. Both may only use facts from this report, and
          Python checks their figures. The result is about their arguments. It is not a rating of the stock.
        </p>
      )}
      {canRetry && (
        <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2">
          <Button className="h-11 px-5 text-base font-semibold" disabled={!canStart} onClick={onStart}>
            {problem ? "Try again" : "Start the debate"}
          </Button>
          {!canStart && <p className="text-sm text-muted-foreground">It needs a finished report.</p>}
        </div>
      )}
    </Panel>
  );
}

function describeStep({ bull, bear, manager }: Debate) {
  if (manager) return "The debate is finished";
  if (bull && bear) return "The Manager weighs the evidence";
  return "The Bull and the Bear choose their facts";
}

function Decision({ debate }: { debate: Debate }) {
  const { manager, first } = debate;
  const verdict = manager?.output;
  return (
    <Panel title="The Manager's view of the debate" note="About the arguments and the past. It is not a rating, not advice and not a forecast." aside={<Tags names={["LLM"]} />} className="sm:p-6">
      <p role="status" className={cn("text-sm text-muted-foreground", manager && "sr-only")}>{describeStep(debate)}</p>
      {!manager && <Lines isActive count={4} className="mt-3 max-w-[68ch]" />}
      {manager?.error && <Failure error={manager.error} />}
      {verdict && (
        <>
          <p className="flex items-center gap-2.5 text-xl font-semibold tracking-tight">
            <ScaleIcon aria-hidden="true" className="size-5 shrink-0" />
            {STRONGER[verdict.stronger]}
          </p>
          <p className="mt-2 max-w-[68ch] leading-relaxed">{verdict.reason}</p>
          <dl className="mt-5 grid gap-x-10 gap-y-4 lg:grid-cols-3">
            {[
              ["Best point of the Bull", verdict.bullPoint], ["Best point of the Bear", verdict.bearPoint], ["What the facts can't tell", verdict.unknown],
            ].map(([name, text]) => (
              <div key={name}>
                <dt className="font-medium">{name}</dt>
                <dd className="mt-1 text-sm text-muted-foreground">{text}</dd>
              </div>
            ))}
          </dl>
        </>
      )}
      {(first || debate.isReplay) && (
        <p className="mt-5 text-xs text-muted-foreground">
          {first && `A coin toss decided that the Manager read ${first === "bull" ? "the Bull" : "the Bear"} first. `}
          {verdict && "Asked again, it can answer differently. "}
          {debate.isReplay && "This is a saved debate, played again."}
        </p>
      )}
    </Panel>
  );
}

function Failure({ error }: { error: string }) {
  const { label, text } = describeFailure(error);
  return (
    <p className="text-muted-foreground">
      <span className="font-medium text-foreground">{label}.</span> {asSentence(text)}
    </p>
  );
}

function SidePanel({ side, debate }: { side: Side; debate: Debate }) {
  const answer = debate[side];
  const Icon = side === "bull" ? ArrowUpRightIcon : ArrowDownRightIcon;
  return (
    <Panel
      title={NAMES[side]}
      note={NOTES[side]}
      aside={<Icon aria-hidden="true" className={cn("size-5", side === "bull" ? "text-positive" : "text-negative")} />}
      className="sm:p-6"
    >
      {!answer && <Lines isActive count={8} />}
      {answer?.error && <Failure error={answer.error} />}
      {answer?.output && (
        <>
          <ol className="space-y-5">
            {answer.output.arguments.map((argument) => (
              <li key={argument.claim}>
                <Claim argument={argument} facts={debate.facts} />
              </li>
            ))}
          </ol>
          <div className="mt-5 rounded-tile bg-(--inner) px-4 py-3">
            <h3 className="text-sm font-medium">Weak spot of its own side</h3>
            <Claim argument={answer.output.weakSpot} facts={debate.facts} className="mt-1 text-sm" />
          </div>
        </>
      )}
    </Panel>
  );
}

/** What the agent says, and below it the facts that it named, word for word from Python. */
function Claim({ argument, facts, className }: { argument: Argument; facts: Fact[]; className?: string }) {
  const used = facts.filter((fact) => argument.facts.includes(fact.number));
  return (
    <div className={className}>
      <p className="wrap-anywhere">{argument.claim}</p>
      <ul aria-label="Facts it used" className="mt-2 space-y-1.5 border-l-2 border-(--line) pl-3 text-[0.8125rem] text-muted-foreground">
        {used.map((fact) => (
          <li key={fact.number} className="wrap-anywhere">
            {fact.headline ? <HeadlineFact text={fact.text} headline={fact.headline} /> : fact.text}
          </li>
        ))}
      </ul>
    </div>
  );
}

function HeadlineFact({ text, headline }: { text: string; headline: NonNullable<Fact["headline"]> }) {
  return (
    <>
      Headline:{" "}
      {headline.url ? (
        <a href={headline.url} target="_blank" rel="noopener noreferrer nofollow" className="underline decoration-input underline-offset-4 hover:decoration-foreground">
          {text}
          <ExternalLinkIcon aria-hidden="true" className="ml-1 inline size-3" />
          <span className="sr-only"> (opens in a new tab)</span>
        </a>
      ) : (
        text
      )}
      {` (${[headline.publisher, headline.day].filter(Boolean).join(", ")})`}
    </>
  );
}
