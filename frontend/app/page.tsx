import { ExampleLink } from "@/components/example-link";
import { SearchBox } from "@/components/search-box";
import { Team } from "@/components/team";

// All three have a saved report, so they also work in replay mode.
const EXAMPLES = ["TCS.NS", "HDFCBANK.NS", "JPM"];

export default function Home() {
  return (
    <div className="flex flex-col gap-16 sm:gap-24">
      <section>
        <h1 className="text-display font-bold">
          Five AI agents study a stock. <span className="sm:block">A&nbsp;sixth sums it up.</span>
        </h1>
        <p className="mt-5 max-w-[64ch] text-lg text-muted-foreground">
          You get one report on the company&apos;s news, numbers, price trend and risk. It shows where the agents agree, where
          they don&apos;t, and how old the data is.
        </p>
        <div className="mt-9 max-w-2xl">
          <SearchBox />
          <p className="mt-4 flex flex-wrap items-center gap-2 text-sm">
            Try one:
            {EXAMPLES.map((ticker) => (
              <ExampleLink key={ticker} ticker={ticker} />
            ))}
          </p>
        </div>
      </section>
      <Team />
    </div>
  );
}
