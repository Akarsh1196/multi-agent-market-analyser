"use client";

import { useEffect, useState } from "react";
import type { Answer } from "./api";

export type Received<T> = { answer: Answer<T>; receivedAt: number };

/** Asks our API once, and again after retry(). received is null while it waits. */
export function useAnswer<T>(ask: (ticker: string, signal: AbortSignal) => Promise<Answer<T>>, ticker: string) {
  const [attempt, setAttempt] = useState(0);
  const [received, setReceived] = useState<Received<T> | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    ask(ticker, controller.signal).then(
      (answer) => setReceived({ answer, receivedAt: Date.now() }),
      () => {}, // it only throws when we stopped it ourselves
    );
    return () => controller.abort();
  }, [ask, ticker, attempt]);

  function retry() {
    setReceived(null);
    setAttempt(attempt + 1);
  }
  return { received, retry };
}
