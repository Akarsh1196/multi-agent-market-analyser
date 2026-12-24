/** Which part of a report is open. It stands in the address, so it can be linked and the Back button works. */
import { useSyncExternalStore } from "react";
import { ANALYSTS, type AnalystId } from "./agents";

export type View = "overview" | "price" | "agents" | "agreement" | "history";

const VIEWS: readonly string[] = ["overview", "price", "agents", "agreement", "history"] satisfies View[];

/** "#risk" opens the agents and there the Risk agent, "#debate" the part with the debate. Anything unknown opens the overview. */
export function readHash(hash: string): { view: View; agent: AnalystId } {
  const name = hash.slice(1);
  const agent = ANALYSTS.find((item) => item.id === name)?.id;
  const view = agent ? "agents" : name === "debate" ? "agreement" : VIEWS.includes(name) ? (name as View) : "overview";
  return { view, agent: agent ?? ANALYSTS[0].id };
}

function subscribe(onChange: () => void) {
  const kinds = ["hashchange", "popstate"];
  kinds.forEach((kind) => window.addEventListener(kind, onChange));
  return () => kinds.forEach((kind) => window.removeEventListener(kind, onChange));
}

export function useHash() {
  return useSyncExternalStore(subscribe, () => window.location.hash, () => "");
}

/** Goes through pushState, because Next.js does not notice a normal jump to a hash and would then break the Back button. */
export function openHash(hash: string) {
  if (hash !== window.location.hash) window.history.pushState(null, "", hash);
  window.dispatchEvent(new HashChangeEvent("hashchange"));
}
