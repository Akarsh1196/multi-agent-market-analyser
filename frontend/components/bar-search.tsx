"use client";

import { useSelectedLayoutSegment } from "next/navigation";
import { SearchBox } from "@/components/search-box";

/** The search in the top bar. The home page has its own, bigger one. */
export function BarSearch() {
  return useSelectedLayoutSegment() === null ? null : <SearchBox isSmall />;
}
