import Link from "next/link";
import { SearchBox } from "@/components/search-box";
import { Team } from "@/components/team";
import { stockPath } from "@/lib/ticker";

const EXAMPLES = ["TCS.NS", "HDFCBANK.NS", "AAPL"];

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
              <Link
                key={ticker}
                href={stockPath(ticker)}
                className="flex h-9 items-center rounded-lg border border-input px-3 font-mono transition-colors hover:bg-accent"
              >
                {ticker}
              </Link>
            ))}
          </p>
        </div>
      </section>
      <Team />
    </div>
  );
}
