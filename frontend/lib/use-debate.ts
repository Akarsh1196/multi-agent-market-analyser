"use client";

import { useEffect, useState } from "react";
import { startDebate } from "./api";
import { type Debate, NO_DEBATE, updateDebate } from "./debate";
import { type Change, follow } from "./report";

/** The debate about one report. A new report has no debate yet, so the old one disappears. */
export function useDebate(reportId: string | null) {
  const [held, setHeld] = useState<{ about: string | null; run: number; debate: Debate }>({ about: null, run: 0, debate: NO_DEBATE });
  const isCurrent = held.about === reportId;
  const debate = isCurrent ? held.debate : NO_DEBATE;
  const run = isCurrent ? held.run : 0;

  // The same as in useReport: a debate that is over must not start again when the visitor comes back to this page.
  const isOver = debate.step === "done" || debate.step === "stopped";
  useEffect(() => {
    if (run === 0 || isOver || reportId === null) return;
    const change = (event: Change) => setHeld((now) => (now.about === reportId ? { ...now, debate: updateDebate(now.debate, event) } : now));
    return follow((signal) => startDebate(reportId, signal), change);
  }, [reportId, run, isOver]);

  function start() {
    setHeld({ about: reportId, run: run + 1, debate: updateDebate(NO_DEBATE, { type: "start" }) });
  }
  return { debate, onStart: start };
}
