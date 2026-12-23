"use client";

import Link from "next/link";
import { wantReport } from "@/lib/report";
import { stockPath } from "@/lib/ticker";

export function ExampleLink({ ticker }: { ticker: string }) {
  return (
    <Link
      href={stockPath(ticker)}
      onClick={() => wantReport(ticker)}
      className="flex h-11 items-center rounded-lg border border-input px-3 font-mono transition-colors hover:bg-accent"
    >
      {ticker}
    </Link>
  );
}
