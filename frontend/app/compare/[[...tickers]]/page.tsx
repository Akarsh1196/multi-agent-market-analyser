import type { Metadata } from "next";
import { Suspense } from "react";
import { CompareView } from "@/components/compare-view";
import { StockSkeleton } from "@/components/stock-view";
import { readTickers } from "@/lib/compare";

type Props = PageProps<"/compare/[[...tickers]]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const tickers = readTickers((await params).tickers);
  return { title: tickers?.length === 2 ? `${tickers[0]} and ${tickers[1]}` : "Compare two stocks" };
}

export default function ComparePage({ params }: Props) {
  return (
    <Suspense fallback={<StockSkeleton />}>
      {params.then(({ tickers }) => (
        <CompareView tickers={readTickers(tickers)} />
      ))}
    </Suspense>
  );
}
