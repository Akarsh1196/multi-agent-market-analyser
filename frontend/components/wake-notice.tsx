"use client";

import { useEffect, useSyncExternalStore } from "react";
import { wakeServer } from "@/lib/api";
import { isServerSlow, onServerWait } from "@/lib/server-wait";

/** Only for the demo: its free server sleeps without visitors. It is woken as soon as somebody opens the site. */
export function WakeNotice() {
  const isSlow = useSyncExternalStore(onServerWait, isServerSlow, () => false);

  useEffect(() => {
    const controller = new AbortController();
    wakeServer(controller.signal).catch(() => {}); // it only throws when we stopped it ourselves
    return () => controller.abort();
  }, []);

  return (
    <div role="status" className="mx-auto w-full max-w-345">
      {isSlow && (
        <p className="glass-panel mt-3 rounded-panel px-4 py-2.5 text-sm">
          <strong className="font-semibold">The free server is waking up.</strong> This can take about a minute. The page goes on by itself.
        </p>
      )}
    </div>
  );
}
