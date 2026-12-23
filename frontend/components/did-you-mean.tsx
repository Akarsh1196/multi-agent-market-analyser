"use client";

import { ExampleLink } from "@/components/example-link";
import { searchStocks } from "@/lib/api";
import { nameFromTicker } from "@/lib/search";
import { useAnswer } from "@/lib/use-answer";

/** For an address with a ticker that does not exist, such as ASIANPAINTS.NS. */
export function DidYouMean({ ticker }: { ticker: string }) {
  const { received } = useAnswer(searchStocks, nameFromTicker(ticker));
  const matches = received?.answer.ok ? received.answer.data.matches.slice(0, 3) : [];
  return (
    // The height is kept free, so nothing jumps when the names arrive.
    <div role="status" className="mt-4 flex min-h-11 flex-wrap items-center gap-2 text-sm">
      {!received && "Looking for similar names"}
      {received && matches.length === 0 && "No similar name found. Search for the company in the bar above."}
      {matches.length > 0 && "Did you mean"}
      {matches.map((match) => (
        <ExampleLink key={match.ticker} ticker={match.ticker} />
      ))}
    </div>
  );
}
