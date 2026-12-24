/** Follows one debate about a finished report. Its messages: facts, agent (bull, bear and manager), then report or failed. */
import { safeUrl } from "./details";
import { formatDay } from "./format";
import { type Change, isObject } from "./report";

export const SIDES = ["bull", "bear"] as const;
export type Side = (typeof SIDES)[number];
type Speaker = Side | "manager";

export type Fact = { number: number; text: string; headline: { day: string; publisher: string; url: string | null } | null };
export type Argument = { claim: string; facts: number[] };
export type Case = { arguments: Argument[]; weakSpot: Argument };
export type Verdict = { stronger: Side | "even"; reason: string; bullPoint: string; bearPoint: string; unknown: string };
type Answer<T> = { output: T; error: null } | { output: null; error: string };

export type Debate = {
  step: "idle" | "starting" | "running" | "done" | "stopped";
  problem: { status: number | null; message: string } | null;
  isReplay: boolean;
  facts: Fact[];
  bull: Answer<Case> | null; // null until it has spoken
  bear: Answer<Case> | null;
  manager: Answer<Verdict> | null;
  /** The side that the Manager read first. A coin toss in Python decides it. */
  first: Side | null;
};

export const NO_DEBATE: Debate = {
  step: "idle", problem: null, isReplay: false, facts: [], bull: null, bear: null, manager: null, first: null,
};

function readFacts(value: unknown): Fact[] {
  if (!Array.isArray(value)) return [];
  return value.filter((item) => isObject(item) && typeof item.number === "number" && typeof item.text === "string").map((item) => ({
    number: item.number,
    text: item.text,
    headline: item.area !== "headline" ? null : {
      day: formatDay(item.date), publisher: typeof item.publisher === "string" ? item.publisher : "", url: safeUrl(item.url),
    },
  }));
}

function readArgument(value: unknown): Argument | null {
  if (!isObject(value) || typeof value.claim !== "string" || !Array.isArray(value.facts)) return null;
  return { claim: value.claim, facts: value.facts.filter((number) => typeof number === "number") };
}

function readCase(output: Record<string, unknown>): Case | null {
  const list = (Array.isArray(output.arguments) ? output.arguments : []).map(readArgument);
  const weakSpot = readArgument(output.weak_spot);
  if (!weakSpot || list.length === 0 || list.includes(null)) return null;
  return { arguments: list as Argument[], weakSpot };
}

function readVerdict(output: Record<string, unknown>): Verdict | null {
  const { stronger, reason, bull_point: bullPoint, bear_point: bearPoint, unknown } = output;
  if (stronger !== "bull" && stronger !== "bear" && stronger !== "even") return null;
  if (![reason, bullPoint, bearPoint, unknown].every((text) => typeof text === "string")) return null;
  return { stronger, reason, bullPoint, bearPoint, unknown } as Verdict;
}

/** Strange content is ignored, so it can never break the page. */
function addAnswer(debate: Debate, value: unknown): Debate {
  if (!isObject(value)) return debate;
  const name = value.agent as Speaker;
  if (!["bull", "bear", "manager"].includes(name)) return debate;
  if (value.ok !== true) return typeof value.error === "string" ? { ...debate, [name]: { output: null, error: value.error } } : debate;
  const output = isObject(value.output) ? (name === "manager" ? readVerdict : readCase)(value.output) : null;
  return output ? { ...debate, [name]: { output, error: null } } : debate;
}

function stop(debate: Debate, status: number | null, message: string): Debate {
  return { ...debate, step: "stopped", problem: { status, message } };
}

export function updateDebate(debate: Debate, change: Change): Debate {
  switch (change.type) {
    case "start":
      return { ...NO_DEBATE, step: "starting" };
    case "refused":
      return stop(debate, change.status, change.message);
    case "started":
      return { ...debate, step: "running", isReplay: change.started.mode === "replay" };
    case "gone":
      return stop(debate, null, "The connection ended before the debate was finished.");
    case "connected":
    case "lost": // the browser comes back by itself
      return debate;
  }
  const { kind, content } = change;
  if (!isObject(content)) return debate;
  if (kind === "facts") return { ...debate, facts: readFacts(content.facts) };
  if (kind === "agent") return addAnswer(debate, content);
  if (kind === "failed") return stop(debate, null, typeof content.error === "string" ? content.error : "The debate failed.");
  if (kind !== "report") return debate;
  const full = [content.bull, content.bear, content.manager].reduce(addAnswer, debate);
  const facts = readFacts(content.facts);
  const first = content.first === "bull" || content.first === "bear" ? content.first : null;
  return { ...full, step: "done", first, facts: facts.length ? facts : full.facts };
}
