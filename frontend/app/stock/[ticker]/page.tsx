import type { Metadata } from "next";
import { Suspense } from "react";
import { StockSkeleton, StockView } from "@/components/stock-view";
import { tickerFromPath } from "@/lib/ticker";

export async function generateMetadata({ params }: PageProps<"/stock/[ticker]">): Promise<Metadata> {
  return { title: tickerFromPath((await params).ticker) ?? "Not a ticker" };
}

export default function StockPage({ params }: PageProps<"/stock/[ticker]">) {
  return (
    <Suspense fallback={<StockSkeleton />}>
      {params.then(({ ticker }) => (
        <StockView ticker={tickerFromPath(ticker)} />
      ))}
    </Suspense>
  );
}
