"use client";

import { useEffect, useReducer, useState } from "react";
import { followReport, IDLE, isWanted, STARTING, update } from "./report";

/** One report of one stock. It lives above the parts of the page, so it goes on while the visitor moves between them. */
export function useReport(ticker: string) {
  const [report, change] = useReducer(update, ticker, (name) => (isWanted(name) ? STARTING : IDLE));
  const [run, setRun] = useState(report.step === "starting" ? 1 : 0);

  // Next.js keeps a page that was left and runs its effects again when the visitor comes back. A report that is over
  // must not start again then. One that was still running is followed further, because the API reuses it.
  const isOver = report.step === "done" || report.step === "stopped";
  useEffect(() => {
    if (run === 0 || isOver) return;
    return followReport(ticker, change);
  }, [ticker, run, isOver]);

  function start() {
    change({ type: "start" });
    setRun(run + 1);
  }
  return { report, start };
}
