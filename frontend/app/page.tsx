import Link from "next/link";
import { ExampleLink } from "@/components/example-link";
import { SearchBox } from "@/components/search-box";
import { Tags } from "@/components/tags";
import { Team } from "@/components/team";
import { Stage } from "@/components/ui/glassy-dashboard";
import { EXAMPLES, IS_DEMO } from "@/lib/demo";

/** The same labels stand next to every figure and text of a report. */
const LABELS = [
  { name: "Maths", text: "Python calculates every figure. The AI never does the maths." },
  { name: "Rules", text: "Fixed rules decide which way an area points and where the agents agree." },
  { name: "FinBERT", text: "A small model for financial text. It scores the wording of each headline." },
  { name: "LLM", text: "Explains the results in plain English. It can be wrong, so the figures stand next to it." },
];

export default function Home() {
  return (
    <Stage>
      <div className="grid grow content-center items-center gap-x-14 gap-y-10 lg:grid-cols-[minmax(0,1.02fr)_minmax(0,1fr)]">
        <section>
          <h1 className="text-display font-bold">
            Five AI agents study a stock. <span className="block">A&nbsp;sixth sums it up.</span>
          </h1>
          <p className="mt-5 max-w-[54ch] text-lg text-muted-foreground">
            {IS_DEMO ? (
              <>
                <strong className="font-semibold text-foreground">The three companies of this demo are made up.</strong> The agents
                are real: they wrote the reports earlier, and you see them played again.
              </>
            ) : (
              <>
                You get one report on the company&apos;s news, numbers, price trend and risk. It shows where the agents agree, where
                they don&apos;t, and how old the data is.
              </>
            )}
          </p>
          <div className="mt-8 max-w-2xl">
            <SearchBox />
            <p className="mt-4 flex flex-wrap items-center gap-1.5 text-sm sm:gap-2">
              Try one:
              {EXAMPLES.map((ticker) => (
                <ExampleLink key={ticker} ticker={ticker} />
              ))}
              <Link href="/compare" className="flex min-h-11 items-center underline underline-offset-4">
                Or compare two stocks
              </Link>
            </p>
          </div>
        </section>
        <section aria-labelledby="team">
          <h2 id="team" className="sr-only">
            How a report is made
          </h2>
          <Team />
        </section>
      </div>
      <section aria-labelledby="labels" className="mt-9">
        <h2 id="labels" className="text-sm font-semibold">
          Every figure and text says who made it
        </h2>
        <ul className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
          {LABELS.map(({ name, text }) => (
            <li key={name} className="rounded-tile border border-(--line) bg-(--inner) px-4 py-3 text-[0.8125rem] text-muted-foreground">
              <Tags names={[name]} className="mb-1.5 text-foreground" />
              {text}
            </li>
          ))}
        </ul>
      </section>
    </Stage>
  );
}
