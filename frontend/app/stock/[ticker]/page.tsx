import type { Metadata } from "next";
import { Suspense } from "react";
import { SearchBox } from "@/components/search-box";
import { StockSkeleton, StockView } from "@/components/stock-view";
import { tickerFromPath } from "@/lib/ticker";

export async function generateMetadata({ params }: PageProps<"/stock/[ticker]">): Promise<Metadata> {
  return { title: tickerFromPath((await params).ticker) ?? "Not a ticker" };
}

export default function StockPage({ params }: PageProps<"/stock/[ticker]">) {
  return (
    <div className="flex flex-col gap-8">
      {/* The fixed height keeps the search box in its place while the company loads. */}
      <div className="min-h-76">
        <Suspense fallback={<StockSkeleton />}>
          {params.then(({ ticker }) => (
            <StockView ticker={tickerFromPath(ticker)} />
          ))}
        </Suspense>
      </div>
      <div className="max-w-2xl">
        <SearchBox label="Look up another stock" />
      </div>
    </div>
  );
}
