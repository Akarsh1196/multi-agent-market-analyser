"use client";

import Link from "next/link";
import { wantReport } from "@/lib/report";
import { stockPath } from "@/lib/ticker";

export function ExampleLink({ ticker }: { ticker: string }) {
  return (
    <Link
      href={stockPath(ticker)}
      onClick={() => wantReport(ticker)}
      className="flex h-11 items-center rounded-full border border-(--line) bg-(--raised) px-3 font-mono sm:px-4 shadow-sm transition-colors hover:border-input"
    >
      {ticker}
    </Link>
  );
}
